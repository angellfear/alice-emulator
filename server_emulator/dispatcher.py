"""Маршрутизация HTTP/WS запросов эмулятора (шаг декомпозиции DEBT-01).

Dispatcher получает runtime как аргумент и ведёт запрос через цепочку:
каталог картинок → websocket (uniproxy) → OTA-обновления → builtin Quasar
(quasar.yandex.net) → каталог эндпоинтов (static/template/script) → честный 404
с note_miss. Алиасы хостов (settings.aliases) приводят Host к каноническому;
WS-сессия остаётся у runtime (sessions — его состояние).

resolve DeviceId , IP клиента через client_peer и журнал recent — здесь;
маршрут запроса — route_mode_for: (sn, device_id, mode); устройство СОЕДИНЕНИЯ
(IP → resolve_by_ip) приоритетнее заявленного в заголовках device_id (экранные
приложения станции подписывают запросы чужим device_id из профиля аккаунта);
устройство без своего маршрута и неизвестное — emulate.
Режимы: emulate — локально; proxy — upstream; hybrid — локально, где есть обработчик,
промах — наверх с отметкой в «Без ответа». Что писать в журнал, решает не маршрут, а опция
устройства «Запись»: local_handler определяет «есть ли обработчик» одной функцией
для всех режимов.
Кому отвечать, решает ещё детектор адресов колонок (station_peers): запрос не колонки —
ПК, телефон — по имени Яндекса вне доменов опознавания уходит настоящему Яндексу
(прозрачный проход, без регистрации устройства и без журнала); HTTP-порт фронт не
охватывает, поэтому та же рамка стоит здесь.
"""
import asyncio
import ipaddress
import json
import logging
import time

from aiohttp import web
from multidict import CIMultiDict

from .identity import collect_device_id
from .catalog import app_info_package
from .endpoints import builtin_covers, clck_json_batch, empty_music_search, empty_save_suggest_history, empty_search_family, find_builtin, protobuf_string_field, remote_cache_prefix, startup_payload, CLCK_JSON_BATCHES
from .front import is_auth_host, panel_host
from . import push_channel
from . import screensaver_settings
from .quasar_replace import (SUPPORTED_CONFIG_GENERATION, apply_local_urls, apply_replacements, config_generation,
                             effective_direct_replace, replaced_headers)
from .upstream import UpstreamError, LOCAL_DOMAIN_PATHS, forward_headers
from .upstream.forward import decoded_json

log = logging.getLogger(__name__)

XIVA_HOST = "push.yandex.ru"  # пуш-канал quasar-realtime колонки
XIVA_PATH = "/v2/subscribe/websocket"


class Dispatcher:
    def __init__(self, runtime):
        self.runtime = runtime

    def client_ip(self, request):
        """Реальный IP клиента. Во встроенном режиме соединение приходит
        внутренним хопом с 127.0.0.1 (фронт терминирует TLS колонки) — тогда
        оригинальный пир берётся у внедрённого резолвера client_peer."""
        runtime = self.runtime
        if runtime.client_peer is not None:
            try:
                peer = runtime.client_peer(request)
                if peer and peer[0]:
                    return peer[0]
            except Exception:
                pass
        return request.remote

    @staticmethod
    def application_device_id(value):
        """DeviceId из JSON-заголовка X-Ya-Application — маркер rpc-запросов станции
        (device_id сидит внутри JSON, отдельного заголовка у этих запросов нет)."""
        if not value:
            return ''
        try:
            decoded = json.loads(value)
        except ValueError:
            return ''
        identifier = decoded.get('device_id') if isinstance(decoded, dict) else None
        return str(identifier).strip() if identifier else ''

    def route_mode_for(self, request):
        """(sn, device_id, mode) маршрута запроса. Маршрут — устройство СОЕДИНЕНИЯ:
        peer-IP → resolve_by_ip (activity.ip пишут только доверенные каналы);
        заявленный в заголовках device_id — фолбэк, если IP не опознан: экранное
        приложение станции подписывает запросы device_id последнего активного
        устройства профиля аккаунта, не своим — маршрут одной колонки не должен
        переключаться чужой заявкой. Расхождение заявки с соединением журналируется.
        Идентичность заявки — тот же resolver и в том же порядке приоритета, что у
        основного пути (collect_device_id: uprx → quasar → ya → X-Ya-Application.device_id
        → query); расхождение источников заявки здесь не журналируется — журнал ведёт
        handle() после повторного сбора. Разрешение чистым resolve (без регистрации).
        Устройство без route_mode и неизвестное — emulate."""
        runtime = self.runtime
        device_id, _report = collect_device_id(
            ('header.x-uprx-device-id', request.headers.get('x-uprx-device-id')),
            ('header.x-yaquasar-device-id', request.headers.get('X-YaQuasarDeviceId')),
            ('header.x-ya-device-id', request.headers.get('X-Ya-Device-Id')),
            ('header.x-ya-application.device_id', self.application_device_id(request.headers.get('X-Ya-Application'))),
            ('query.device_id', request.query.get('device_id')))
        claimed = runtime.identities.resolve(device_id) if device_id else None
        connection = runtime.identities.resolve_by_ip(self.client_ip(request))
        if connection is not None and claimed is not None and connection.get('sn') != claimed.get('sn'):
            report = {'connection': connection.get('sn'), 'claimed': claimed.get('sn'), 'device_id': device_id}
            runtime.recent = (runtime.recent + [{'kind': 'http', 'host': request.host, 'route_mismatch': report}])[-30:]
            runtime.server_log.log("warning", "http", "Маршрут по соединению: заявленный DeviceId чужой",
                                   host=request.host, route_mismatch=report)
        device = connection or claimed
        if device:
            return device.get('sn'), device_id or None, (device.get('route_mode') or 'emulate')
        return None, device_id or None, 'emulate'

    def local_domain_host(self, request, host=None, path=None):
        """Запрос на локальный домен (server.json local_domain) по пути хоста Яндекса —
        голосовой канал (uniProxyUrl), gproxy/ATS, отчёты startup (LOCAL_DOMAIN_PATHS,
        upstream/__init__.py) — обслуживается как запрос к этому хосту; иначе host
        без изменений."""
        from .quasar_rules import local_domain
        current = (host or request.host or "").split(':', 1)[0].rstrip('.').lower()
        domain = local_domain(self.runtime).lower()
        if not domain or current != domain:
            return host
        target = path or request.path
        return next((name for prefix, name in LOCAL_DOMAIN_PATHS
                     if target == prefix or target.startswith(prefix.rstrip('/') + '/')), host)

    def canonical_host(self, request, host=None):
        """Канонический хост запроса: алиасы settings.aliases приводят Host к настоящему."""
        host = host or request.host.split(':', 1)[0]
        alias = str(self.runtime.settings.get('aliases', {}).get(host.lower()) or '')
        if alias.lower().startswith(('http://', 'https://')):
            return host.lower()  # полный upstream (тесты, кастомные сервера): хост устройства каноничен
        return (alias or host).lower()

    def is_sync_info(self, host, path):
        """Опрос конфига самой станцией (/get_sync_info на quasar.yandex.net) — в любом
        маршруте заявка совпадает с соединением по построению: IP доверенный."""
        return host == 'quasar.yandex.net' and (path or '').split('?', 1)[0] == '/get_sync_info'

    def is_own_name(self, request):
        """Запрос адресован самому эмулятору по имени: литеральный IP, имя локальной сети или
        локальный домен (front.panel_host) — обслуживается всегда, кто бы ни подключился."""
        from .quasar_rules import local_domain
        name = (request.host or '').strip().strip('.')
        if name.startswith('['):
            name = name[1:].split(']', 1)[0]
        else:
            name = name.split(':', 1)[0]
        if not name:
            return True
        try:
            ipaddress.ip_address(name)
            return True
        except ValueError:
            return panel_host(name, local_domain(self.runtime))

    def station_traffic(self, request, host):
        """Обслуживает ли эмулятор запрос. Детектор адресов колонок (station_peers.intercept):
        адреса нет, loopback или колонка — эмулятор; адрес самого сервера — настоящий Яндекс;
        прочие — эмулятор только на доменах опознавания. Имя самого эмулятора (IP, имя
        локальной сети, локальный домен) обслуживается всегда, кто бы ни подключился."""
        peers = self.runtime.station_peers
        if peers.intercept(self.client_ip(request), host, self.runtime.settings.get('aliases') or {}):
            return True
        return self.is_own_name(request)  # читает server.json — только для трафика не колонки

    def local_handler(self, host, method, path):
        """Есть ли у эмулятора обработчик HTTP-запроса (host — канонический, path — без query).
        Без побочных эффектов: ничего не выполняет, только сверяет маршруты. Сомнение
        (скриптовый эндпоинт, ответ builtin может зависеть от устройства) — builtin считается
        обработчиком, скрипт — нет: запрос пишется в режиме «Нет обработчиков»."""
        runtime = self.runtime
        host = (host or '').lower()
        if host == 'rpc.alice.yandex.net' and path in ('/gproxy/get_app_catalog', '/gproxy/get_app_info'):
            return True  # каталог и карточка приложений: ответ собирает эмулятор или отдаёт наблюдённый
        if host == 'rpc.alice.yandex.net' and method == 'POST' and path == '/ats_client/register_user':
            return True  # регистрация ATS: 208 + uid пользователя (диспетчер)
        if screensaver_settings.handles(host, method, path):
            return True  # заставки: выбор хранится и зеркалится (screensaver_settings)
        if runtime.updates.match(host, path, method):
            return True
        if host == 'quasar.yandex.net' and runtime.quasar.handles(method, path):
            return True
        endpoint = runtime.endpoints.find(host, method, path)
        return bool(endpoint and endpoint.get('enabled') and endpoint.get('mode') != 'script') \
            or builtin_covers(host, method, path)  # встроенные ответы без эндпоинтов

    def journal_emulated(self, request, host, path, started, sn, device_id, body, status, headers, output):
        """Запись ответа эмулятора в журнал — по опции «Запись» устройства (source=emulator)."""
        upstream = getattr(self.runtime, 'upstream', None)
        if upstream is None or upstream.record_mode(sn) == 'off':
            return
        handled = self.local_handler(host, request.method, path)
        upstream.record_emulated(sn, device_id, handled, host, request.method, str(request.rel_url), status,
                                 list(request.headers.items()), list(headers.items()), body, output, started)

    def remember_sync_headers(self, request, device):
        """Заголовки последнего опроса конфига — только в памяти, по SN
        (кнопка «Получить с оригинального сервера»); в БД/state не пишутся."""
        self.runtime.quasar_sync_headers[device['sn']] = {
            'ts': time.time(), 'query': request.query_string,
            'headers': [[k, v] for k, v in request.headers.items()
                        if k.lower() not in ('host', 'content-length')]}

    @staticmethod
    def sync_info_transparent(device):
        """Замены get_sync_info в маршруте «Прозрачно» — источник «Напрямую» и
        галочка «И в прозрачном маршруте» (state.quasar_direct_transparent) устройства."""
        state = device.get('state') or {}
        return state.get('quasar_source') == 'direct' and state.get('quasar_direct_transparent') is True

    async def app_catalog_response(self, request, host, path, record=None, device_sn=None,
                                   device_id=None, body=None, started=None):
        """get_app_catalog при любом маршруте устройства (режимы каталога direct/merged/own).
        База direct/merged — живой ответ Яндекса (мост upstream; петлю закрывает резолвер
        внешнего DNS) с кешем последнего удачного ответа; нет ни облака, ни кеша — merged
        отдаёт только свои приложения, direct — честный 502. own — сразу свои."""
        runtime = self.runtime
        catalog = runtime.catalog
        mode = catalog.value.get('mode', 'direct')
        started = started or time.monotonic()
        if body is None:
            body = await request.read()
        output, status = None, 200
        headers = {'Content-Type': 'application/x-protobuf'}
        if mode in ('direct', 'merged'):
            base = None
            target = runtime.upstream.target_for_host('rpc.alice.yandex.net', '/gproxy/get_app_catalog')
            try:
                _status, headers_up, payload = await runtime.upstream.forwarder.http(
                    request.method, target, request.headers, body or b'', journal=False,
                    host='rpc.alice.yandex.net', path=path)
                if _status == 200 and payload:
                    if payload[:2] == bytes((0x1f, 0x8b)):
                        import zlib
                        inflater = zlib.decompressobj(31)
                        payload = inflater.decompress(payload, 8 * 1024 ** 2 + 1)
                        if len(payload) > 8 * 1024 ** 2 or not inflater.eof:
                            raise ValueError('Каталог превышает лимит')
                    catalog.store_upstream(payload)
                    base = payload
            except (UpstreamError, ValueError) as exc:
                runtime.server_log.log('warning', 'http', 'Каталог Яндекса не получен',
                                       host='rpc.alice.yandex.net', error=str(exc)[:200])
            if base is None:
                base, _stamp = catalog.upstream_cache()
            if base is not None:
                output = base if mode == 'direct' else catalog.patch(base)
            elif mode == 'direct':
                status = 502
                output = b'{"error":"app_catalog_unavailable"}'
                headers = {'Content-Type': 'application/json'}
        if output is None:  # режим own или merged без базы и кеша
            output = catalog.build_own(catalog.value.get('public_base_url'))
        self.journal_emulated(request, host, path, started, device_sn, device_id,
                              body or b'', status, headers, output)
        return web.Response(status=status, body=output, headers=headers)

    async def app_info_response(self, request, host, path, record=None, device_sn=None,
                                device_id=None, body=None, started=None):
        """get_app_info при любом маршруте устройства (те же режимы каталога direct/merged/own).
        Своё приложение (package есть в каталоге) в режимах own/merged — ответ генерируется из
        записи каталога (описание, иконка, версия, директива установки); остальное — живой ответ
        Яндекса (мост upstream), распакованный на эмуляторе: данные всегда актуальны, кеш не
        используется. Эмулятор всегда отдаёт свой сгенерированный ответ, а не захваченный
        когда-то статический. Своего приложения нет в каталоге и Яндекс недоступен — честный 502."""
        runtime = self.runtime
        catalog = runtime.catalog
        mode = catalog.value.get('mode', 'direct')
        started = started or time.monotonic()
        if body is None:
            body = await request.read()
        package = app_info_package(body)
        own = next((a for a in catalog.apps() if a.get('package') == package), None) if package else None
        output, status = None, 200
        headers = {'Content-Type': 'application/x-protobuf'}
        if own is not None and mode in ('own', 'merged'):
            output = catalog.app_info(own, catalog.value.get('public_base_url'))
        if output is None:  # чужое приложение (или direct) — живой Яндекс
            target = runtime.upstream.target_for_host('rpc.alice.yandex.net', '/gproxy/get_app_info')
            try:
                _status, _headers_up, payload = await runtime.upstream.forwarder.http(
                    request.method, target, request.headers, body or b'', journal=False,
                    host='rpc.alice.yandex.net', path=path)
                if _status == 200 and payload:
                    if payload[:2] == bytes((0x1f, 0x8b)):
                        import zlib
                        inflater = zlib.decompressobj(31)
                        payload = inflater.decompress(payload, 8 * 1024 ** 2 + 1)
                        if len(payload) > 8 * 1024 ** 2 or not inflater.eof:
                            raise ValueError('Информация о приложении превышает лимит')
                    output = payload
            except (UpstreamError, ValueError) as exc:
                runtime.server_log.log('warning', 'http', 'Информация о приложении Яндекса не получена',
                                       host='rpc.alice.yandex.net', error=str(exc)[:200])
        if output is None:  # облака нет — своё из каталога, чужое честной ошибкой
            if own is not None:
                output = catalog.app_info(own, catalog.value.get('public_base_url'))
            else:
                status = 502
                output = b'{"error":"app_info_unavailable"}'
                headers = {'Content-Type': 'application/json'}
        self.journal_emulated(request, host, path, started, device_sn, device_id,
                              body or b'', status, headers, output)
        return web.Response(status=status, body=output, headers=headers)

    # встроенные ответы без эндпоинтов --------------------------------------
    AVATARS_CACHE_LIMIT = 200 * 1024 * 1024  # суммарный размер кеша обложек
    AVATARS_TTL = 7 * 86400

    async def builtin_answer(self, request, host, path, route_mode="emulate"):
        """Ответы, для которых не нужен ни эндпоинт, ни Яндекс: метрики и телеметрия
        (принять и выбросить), проверки связи, RPC-подсказки и тизеры, обложки музыки
        (пересылка с кешем на диске), подписка на push. Вызывается, когда
        каталог эндпоинтов промахнулся, — пользовательский эндпоинт перекрывает встроенный.
        None — встроенного ответа нет."""
        if request.method in ('GET', 'HEAD') and (host or '').lower() == 'egress.yandex.net':
            # проверка исходящего IP: адрес, с которого колонка пришла (как видит сервер)
            return 200, self.client_ip(request).encode(), {'Content-Type': 'text/plain'}
        if request.method == 'POST' and (host or '').lower() == 'quasar.yandex.net' \
                and path == '/push_subscribe' and route_mode == 'emulate':
            # подписка на push-канал: sign/ts подписывает локальный ключ — тот же
            # ключ сервер канала «Эмуляции» проверяет при открытии WS (push_channel).
            # В «Прозрачном»/«Вместе» подписка остаётся настоящему сервису: WS там
            # мостится к нему, чужой знак он отверг бы (петля переподписок)
            return 200, json.dumps(push_channel.subscribe(self.runtime.quasar.key)).encode(), \
                {'Content-Type': 'application/json'}
        if request.method == 'POST' and (host or '').lower() == 'rpc.alice.yandex.net' \
                and path == '/gproxy/music_search' and route_mode == 'emulate':
            # поиск по музыке с экрана: в «Эмуляции» своей фонотеки нет — честный
            # пустой результат, сгенерированный по схеме (Type — эхо запроса), экран
            # показывает «ничего не найдено»; в «Прозрачном»/«Вместе» поиск уходит
            # настоящему сервису — там выдача живая
            return 200, empty_music_search(await request.read()), \
                {'Content-Type': 'application/x-protobuf'}
        if request.method == 'POST' and (host or '').lower() == 'rpc.alice.yandex.net' \
                and path == '/gproxy/save_search_suggest_history' and route_mode == 'emulate':
            # сохранение подсказок поиска: пустое подтверждение (историю ведёт
            # настоящий сервис в «Прозрачном»/«Вместе»)
            return 200, empty_save_suggest_history(), \
                {'Content-Type': 'application/x-protobuf'}
        if request.method == 'POST' and (host or '').lower() == 'rpc.alice.yandex.net' \
                and path in ('/gproxy/search', '/gproxy/get_search_suggests',
                             '/gproxy/get_tv_promo_phrases',
                             '/gproxy/get_account_list_voice_controls') \
                and route_mode == 'emulate':
            # голосовой поиск и обслуги (подсказки, промо-фразы, голосовое управление
            # аккаунтами): своей выдачи в «Эмуляции» нет — честный пустой результат
            # по схеме; в «Прозрачном»/«Вместе» отвечает настоящий сервис
            return 200, empty_search_family(path), \
                {'Content-Type': 'application/x-protobuf'}
        if request.method == 'GET' and (host or '').lower() == 'sba.yandex.net' \
                and path == '/urlinfo' and route_mode == 'emulate':
            # браузер экрана спрашивает метаданные и безопасность адреса: в «Эмуляции»
            # сети нет — пустой объект, страница открывается без обогащения; в
            # «Прозрачном»/«Вместе» — настоящий ответ сервиса
            return 200, b'{}', {'Content-Type': 'application/json'}
        entry = find_builtin(host, request.method, path)
        if entry is not None:
            return entry['status'], entry['body'], entry['headers']
        cache_host = remote_cache_prefix(host, request.method, path)
        if cache_host is not None:
            # обложки, значки, картины, JS дисплеев, видео-заставки, словари —
            # пересылка с кешем на диске
            return await self._avatar(request, cache_host, path)
        return None

    def _read_avatar(self, key):
        """Кеш обложки: (body, content_type, ts) или None. Файл <key>.bin + <key>.meta
        (первая строка — время загрузки, вторая — content-type)."""
        directory = self.runtime.directory / 'cache' / 'avatars'
        try:
            body = (directory / (key + '.bin')).read_bytes()
            first, _, rest = (directory / (key + '.meta')).read_text(encoding='ascii').partition('\n')
            return body, rest.strip() or 'image/jpeg', float(first)
        except (OSError, ValueError):
            return None

    def _store_avatar(self, key, body, content_type):
        """Обложка в кеш (state/cache/avatars) с вытеснением самого старого по лимиту и сроку."""
        directory = self.runtime.directory / 'cache' / 'avatars'
        try:
            directory.mkdir(parents=True, exist_ok=True)
            (directory / (key + '.bin')).write_bytes(body)
            (directory / (key + '.meta')).write_text(f"{time.time()}\n{content_type or 'image/jpeg'}", encoding='ascii')
            files = sorted((p for p in directory.iterdir() if p.suffix == '.bin'), key=lambda p: p.stat().st_mtime)
            total = sum(p.stat().st_size for p in files)
            for path in files:
                if total <= self.AVATARS_CACHE_LIMIT and time.time() - path.stat().st_mtime <= self.AVATARS_TTL:
                    break
                total -= path.stat().st_size
                path.unlink(missing_ok=True)
                (directory / (path.stem + '.meta')).unlink(missing_ok=True)
        except OSError:
            pass

    async def _avatar(self, request, host, path):
        """Контент с настоящего сервера (REMOTE_CACHE — обложки, JS дисплеев, видео-заставки…):
        пересылка настоящему серверу (в эмуляции и гибриде), ответ кешируется;
        без сети — кеш (даже протухший), затем 404. Range-запросы проходят
        насквозь без кеша (частичный ответ нельзя сохранять как целый)."""
        import hashlib
        runtime = self.runtime
        key = hashlib.sha1((host + path + '?' + request.query_string).encode('utf-8', 'ignore')).hexdigest()
        ranged = bool(request.headers.get('Range'))
        if not ranged:
            cached = self._read_avatar(key)
            if cached is not None and time.time() - cached[2] <= self.AVATARS_TTL:
                return 200, cached[0], {'Content-Type': cached[1], 'Cache-Control': 'max-age=86400'}
        target = runtime.upstream.target_for_host(host, str(request.rel_url))
        status, headers, payload = 0, [], b''
        try:
            status, headers, payload = await runtime.upstream.forwarder.http(
                request.method, target, request.headers, b'', journal=False,
                host=host, path=path)
        except UpstreamError as exc:
            runtime.server_log.log('warning', 'http', 'Обложка не получена — отвечаю из кеша',
                                   host=host, error=str(exc)[:200])
        keep = ('content-type', 'cache-control', 'etag', 'expires', 'accept-ranges')
        if status == 200 and payload and not ranged:
            content_type = next((v for k, v in headers if k.lower() == 'content-type'), 'image/jpeg')
            self._store_avatar(key, payload, content_type)
        if status in (200, 206):
            return status, payload, {k: v for k, v in headers if k.lower() in keep}
        cached = None if ranged else self._read_avatar(key)
        if cached is not None:
            return 200, cached[0], {'Content-Type': cached[1], 'Cache-Control': 'max-age=86400'}
        return 404, b'{"error":"avatar_unavailable"}', {'Content-Type': 'application/json'}

    async def direct_sync_info(self, request, device, device_id, sn, body, upstream):
        """«Напрямую»: get_sync_info пересылается настоящему quasar.yandex.net,
        ответ колонке без изменений (кроме замен regexp устройства — quasar_replace.py);
        успешный JSON сохраняется в state.quasar_direct_last (оригинал; body_sent — после замен).
        Ошибка соединения/петли — 502 (как отвечает механизм); сохранённый
        последний ответ не затирается."""
        runtime = self.runtime
        target = upstream.target_for(request, host='quasar.yandex.net')
        try:
            status, headers, payload = await upstream.forwarder.http(
                request.method, target, request.headers, body,
                journal=upstream.recording(sn, handled=True),  # у эмулятора для get_sync_info обработчик есть
                host='quasar.yandex.net', path=str(request.rel_url),
                device_sn=sn, device_id=device_id)
        except UpstreamError as exc:
            return web.json_response({'error': 'upstream_unavailable', 'detail': str(exc)[:200]}, status=502)
        replaced = None
        if status == 200 and sn:
            # замены regexp в ответе (поставляемая защита + правила устройства); сломанный JSON колонке не уходит
            replaced = apply_replacements(effective_direct_replace((device.get('state') or {}).get('quasar_direct_replace')),
                                          headers, payload)
            if replaced and 'error' in replaced:
                runtime.recent = (runtime.recent + [{'kind': 'quasar_replace', 'device_sn': sn,
                                                     'error': replaced['error']}])[-30:]
                # замены сломали JSON — администратор должен это увидеть
                runtime.server_log.log("error", "quasar", "Замены regexp сломали ответ get_sync_info",
                                       device_sn=sn, error=str(replaced['error'])[:200])
                replaced = None
            from .quasar_rules import local_domain, local_urls
            replaced = apply_local_urls(local_urls(device, local_domain(runtime)), headers, payload, replaced)
            parsed = decoded_json(headers, payload)
            if parsed is not None:
                # поколение конфига в ответе Яндекса: детект по маркерам нового поколения
                generation = config_generation(parsed)
                if generation is not None and generation != SUPPORTED_CONFIG_GENERATION:
                    runtime.server_log.log("warning", "quasar",
                                           "Яндекс прислал конфиг нового поколения — применяются поставляемые защиты get_sync_info",
                                           device_sn=sn)
                # state перечитывается под lock: снимок до пересылки устарел — правки UI за время
                # запроса (режим, переопределения) иначе откатились бы
                last = {'ts': time.time(), 'status': status, 'body': parsed}
                if replaced:
                    last.update(body_sent=json.loads(replaced['text']), replaced=replaced['applied'])
                async with runtime.lock:
                    current = next((d for d in runtime.identities.data['devices'] if d.get('sn') == sn), None)
                    if current is not None:
                        state = dict(current.get('state') or {})
                        state['quasar_direct_last'] = last
                        if generation is not None:
                            state['upstream_config_generation'] = generation
                        runtime.identities.mutate({'operation': 'state', 'sn': sn, 'state': state})
        if replaced:
            return web.Response(status=status, body=replaced['payload'],
                                headers=CIMultiDict(replaced_headers(forward_headers(headers))))
        return web.Response(status=status, body=payload, headers=CIMultiDict(forward_headers(headers)))

    async def handle_update(self, request, host, path, record=None):
        runtime = self.runtime
        endpoint = runtime.updates.match(host, path, request.method)
        if not endpoint:
            return None
        if request.headers.get('X-Alice-Update-Probe') == '1':
            return web.json_response({'error': 'update_probe_loop'}, status=508)
        started = time.monotonic()
        body = await request.read()
        # Единый resolver транспортных DeviceId (приоритет query > quasar > uprx);
        # расхождение независимых источников журналируется, не разрешается молча
        device_id, id_report = collect_device_id(
            ('query.device_id', request.query.get('device_id')),
            ('header.x-yaquasar-device-id', request.headers.get('X-YaQuasarDeviceId')),
            ('header.x-uprx-device-id', request.headers.get('x-uprx-device-id')))
        if id_report['mismatch']:
            runtime.recent = (runtime.recent + [{'kind': 'http', 'host': host, 'device_id_report': id_report}])[-30:]
            runtime.server_log.log("warning", "http", "Расхождение DeviceId в OTA-запросе",
                                   host=host, device_id_report=id_report)
        # OTA-запрос — тоже представление устройства: маркер есть — строка в реестре.
        # Обновление просит сам updater станции, не экранное приложение — IP доверенный
        device = runtime.identities.observe(device_id, source=id_report['resolved_from'], ip=self.client_ip(request),
                                            register=True, trusted=True) if device_id else None
        status, output, headers, original, attempt = await runtime.updates.handle(
            endpoint, request.query_string, request.headers, body, device, device_id, runtime.update_fetch,
            client_ip=self.client_ip(request))
        if record:
            record({'request_original': body, 'request_sent': body, 'response_original': original, 'response_sent': output},
                   kind='http', direction='exchange', status=status, size=len(body) + len(output), request_size=len(body),
                   response_size=len(output), headers={'request_original': list(request.headers.items()),
                                                      'response_original': list(headers.items())},
                   update_attempt=attempt['id'], update_policy=attempt['policy'],
                   device_sn=attempt['device_sn'], user_id=attempt['user_id'])
        self.journal_emulated(request, host, path, started, device['sn'] if device else None, device_id,
                              body, status, headers, output)
        return web.Response(status=status, body=output, headers=headers)

    async def _endpoint_script(self, endpoint, request, host, path, body, device, device_id):
        """Обработчик <id>.py эндпоинта → (status, bytes, headers) или None (ответ JSON-файла).
        Ошибка скрипта — 500 с текстом ошибки, в журнал recent; сервер не падает."""
        runtime = self.runtime
        from .endpoint_scripts import ScriptRequest, encode, failure
        script = ScriptRequest(request.method, host, path, dict(request.query), request.headers, bytes(body or b""),
                               client_ip=self.client_ip(request), device_id=device_id or "", device=device)
        try:
            result = await runtime.endpoint_scripts.run(runtime.endpoints.script_path(endpoint), script, runtime)
        except Exception as exc:  # noqa: BLE001 — любой сбой пользовательского кода
            detail = failure(exc)
            runtime.recent = (runtime.recent + [{"kind": "endpoint_script", "id": endpoint["id"], "error": detail[-300:]}])[-30:]
            runtime.server_log.log("error", "scripts", f"Ошибка обработчика эндпоинта {endpoint['id']}",
                                   host=host, path=str(path)[:200], error=detail[-200:])
            return 500, json.dumps({"error": "endpoint_script", "detail": detail}, ensure_ascii=False).encode(), \
                {"Content-Type": "application/json"}
        if result is None:
            return None
        status, output, content_type, extra = encode(result, endpoint.get("content_type") or "application/json")
        return status, output, {"Content-Type": content_type, **extra}

    async def handle(self, request, host=None, path=None, record=None):
        """Единая точка HTTP-маршрутизации эмуляции (прежний Runtime.dispatch)."""
        runtime = self.runtime
        started = time.monotonic()
        if request.path.startswith('/__catalog/'):
            request.match_info['hash'] = request.path.rsplit('/', 1)[-1]
            return await (runtime.catalog.icon(request) if '/icon/' in request.path else runtime.catalog.download(request))
        upstream = getattr(runtime, "upstream", None)
        host = self.local_domain_host(request, host, path)
        sn, device_id, route_mode = self.route_mode_for(request)
        auth = request.headers.get("Authorization", "")
        if sn and auth.startswith("OAuth "):
            # OAuth аккаунта: захват только от опознанной колонки — копилка по SN для поставщика Яндекс.Музыки
            from . import music
            music.note_token(runtime, auth[6:], sn=sn, ip=request.remote)
        is_ws = request.headers.get("Upgrade", "").lower() == "websocket"
        canonical = self.canonical_host(request, host)
        if is_auth_host(canonical):
            # Хосты авторизации — только настоящий Яндекс при любом маршруте: фронт
            # туннелирует их на TLS-порте (front.py), здесь — случай выключенного
            # фронта, TLS терминирует aiohttp. Решение сразу после route_mode_for,
            # до остальных обработчиков; проход и журнал — как в «Прозрачно»,
            # запись — по опции «Запись» устройства.
            if upstream is None:
                return web.json_response({'error': 'upstream_unavailable',
                                          'hint': 'Хосты авторизации пересылаются Яндексу, а upstream не настроен'},
                                         status=502)
            target = upstream.target_for(request, host=host, path=path, websocket=is_ws)
            observed = None
            if device_id:
                observed = runtime.identities.observe(device_id, source='header.x-uprx-device-id',
                                                      ip=self.client_ip(request), register=True)
                sn = observed['sn'] if observed else sn
            handled = upstream.record_mode(sn) == 'off' or self.local_handler(canonical, request.method,
                                                                              path or request.path)
            try:
                return await upstream.serve(request, target, host=host, path=path,
                                            journal=upstream.recording(sn, handled), unhandled=not handled,
                                            device_sn=sn, device_id=device_id)
            except UpstreamError as exc:
                # как в остальных ветках пересылки — 502, а не 500 от aiohttp
                # (дубль записи в журнал сервера); сбой наверхом уже записан forward.py
                return web.json_response({'error': 'upstream_unavailable', 'detail': str(exc)[:200]}, status=502)
        if upstream is not None and not self.station_traffic(request, canonical):
            # не колонка (ПК, телефон) по имени Яндекса вне доменов опознавания — прозрачный
            # проход настоящему Яндексу: без регистрации устройства и без журнала
            target = upstream.target_for(request, host=host, path=path, websocket=is_ws)
            try:
                return await upstream.serve(request, target, host=host, path=path, journal=False,
                                            device_sn=None, device_id=None)
            except UpstreamError as exc:
                return web.json_response({'error': 'upstream_unavailable', 'detail': str(exc)[:200]}, status=502)
        # Потоки музыки поставщика (storage/strm) колонка качает сама — прозрачный проход
        # во всех маршрутах, кроме «Прозрачно» (там и так наверх; в «Напрямую» иначе
        # остаётся «Без ответа» и трек не играет)
        host_clean = (host or "").rstrip(".").lower()
        if upstream is not None and route_mode != "proxy" and (host_clean == "storage.yandex.net"
                                                               or host_clean.endswith(".strm.yandex.net")):
            target = upstream.target_for(request, host=host, path=path or request.path)
            return await upstream.serve(request, target, host=host, path=path or request.path,
                                        journal=upstream.recording(sn, False), unhandled=True,
                                        device_sn=sn, device_id=device_id)
        if is_ws and (path or request.path) == XIVA_PATH:
            # Пуш-канал xiva (quasar-realtime): колонка держит его на локальном домене
            # (system_config.pushd.xivaSubscribeUrl) или на push.yandex.ru. pushd не
            # передаёт device_id — режим маршрута берём у устройства по SN из session
            # (его станция называет сама), затем по IP; устройство из заголовков уже
            # учтено в route_mode выше.
            device = None
            if not sn and not device_id:
                device = runtime.identities.resolve_sn(request.query.get("session")) \
                    or runtime.identities.resolve_by_ip(self.client_ip(request))
                if device:
                    route_mode = device.get('route_mode') or 'emulate'
            if route_mode != 'emulate' and upstream is not None:
                # «Прозрачно»/«Вместе»: кадры отдаёт настоящий сервис — у устройства
                # свой реальный OAuth; правило: локальный канал обслуживает «Эмуляцию»
                xiva_sn = sn or request.query.get("session") or None
                target = upstream.target_for_host(XIVA_HOST, XIVA_PATH, request.query_string, websocket=True)
                return await upstream.serve(request, target, host=XIVA_HOST, path=XIVA_PATH,
                                            journal=lambda: upstream.record_mode(xiva_sn),
                                            device_sn=xiva_sn, device_id=device_id or xiva_sn)
            # «Эмуляция» (и устройства без маршрута): локальный сервер канала —
            # подпись локальным ключом, кадры по образцу живого обмена; соединение
            # пишется в журнал трафика по опции «Запись» устройства — с реальным
            # путём и заголовками: по ним видно, чем подписывается колонка
            tap = None
            if upstream is not None:
                real_path = request.path + ("?" + request.query_string if request.query_string else "")
                tap = upstream.ws_tap('emulator', XIVA_HOST, real_path,
                                      headers=list(request.headers.items()),
                                      sn=sn or (device or {}).get('sn'),
                                      device_id=device_id or (device or {}).get('device_id'))
                tap.start()
            ws = None
            try:
                ws = await push_channel.serve(request, runtime, tap=tap)
                return ws
            finally:
                if tap is not None:
                    # код закрытия различает: 1000 — канал закрыл сам (невалидный
                    # знак), 0/None — колонка оборвала TCP
                    tap.close(ws.close_code if ws is not None else None)
        if upstream is not None and route_mode == "proxy":
            # прямой проход — WS мостом, HTTP пересылкой. Запись в журнал — по опции
            # «Запись» устройства: HTTP решается здесь, WS — на каждом кадре.
            # Устройство наблюдается: колонка остаётся в реестре, маршрут виден и сменяем в UI.
            observed = None
            if device_id:
                # опрос конфига — заявка самой станции: IP соединения доверенный и в «Прозрачно»
                # (device_id она называет в query — так и подписываем канал опознания)
                sync_info = self.is_sync_info(canonical, path or request.path)
                observed = runtime.identities.observe(device_id, source='query.device_id' if sync_info else 'header.x-uprx-device-id',
                                                      ip=self.client_ip(request), register=True, trusted=sync_info)
                sn = observed['sn'] if observed else sn
            target = upstream.target_for(request, host=host, path=path, websocket=is_ws)
            if is_ws:
                return await upstream.serve(request, target, host=host, path=path,
                                            journal=lambda: upstream.record_mode(sn),
                                            device_sn=sn, device_id=device_id)
            if observed is not None and canonical == 'quasar.yandex.net' and (path or request.path) == '/get_sync_info' \
                    and self.sync_info_transparent(observed):
                # «Напрямую» + «И в прозрачном маршруте» — замены применяются и здесь;
                # остальной трафик маршрута идёт прямым проходом ниже
                body = await request.read()
                self.remember_sync_headers(request, observed)
                return await self.direct_sync_info(request, observed, device_id, observed['sn'], body, upstream)
            # обновления прошивки перехватываются при любом маршруте, и в «Прозрачно» —
            # политика вкладки «Устройства → Обновления» действует и здесь; ответ по ней, запись
            # в журнал — как в эмуляции (journal_emulated по опции «Запись»); остальное — наверх
            update = await self.handle_update(request, canonical, path or request.path, record)
            if update is not None:
                return update
            # каталог приложений — режимы direct/merged/own при любом маршруте
            if canonical == 'rpc.alice.yandex.net' and (path or request.path) == '/gproxy/get_app_catalog':
                return await self.app_catalog_response(request, canonical, path or request.path,
                                                       record=record,
                                                       device_sn=observed['sn'] if observed else sn,
                                                       device_id=device_id)
            # карточка приложения — свои из каталога, чужие живым Яндексом
            if canonical == 'rpc.alice.yandex.net' and (path or request.path) == '/gproxy/get_app_info':
                return await self.app_info_response(request, canonical, path or request.path,
                                                    record=record,
                                                    device_sn=observed['sn'] if observed else sn,
                                                    device_id=device_id)
            handled = upstream.record_mode(sn) == 'off' or self.local_handler(canonical, request.method, path or request.path)
            try:
                return await upstream.serve(request, target, host=host, path=path,
                                            journal=upstream.recording(sn, handled), unhandled=not handled,
                                            device_sn=sn, device_id=device_id)
            except UpstreamError as exc:
                # как в остальных ветках пересылки — 502, а не 500 от aiohttp
                # (дубль записи в журнал сервера); сбой наверхом уже записан forward.py
                return web.json_response({'error': 'upstream_unavailable', 'detail': str(exc)[:200]}, status=502)
        if is_ws:
            # emulate/hybrid (фаза 1): WS целиком эмулируется — необработанные AAPI-сообщения
            # попадают в «Без ответа», как сейчас; пересылка отдельных сообщений наверх —
            # фаза 2, отдельное задание.
            return await runtime.websocket(request, record)
        body = await request.read()
        silencer_used = False  # встроенный ответ без эндпоинта — журнал «Запись» не пишется
        host = host or request.host.split(':', 1)[0]
        canonical_host = self.canonical_host(request, host)
        # /get_sync_info — свой конфиг-поллинг станции: заявка совпадает с
        # соединением по построению, её IP — доверенный (для маршрута по соединению)
        sync_info_route = self.is_sync_info(canonical_host, path or request.path)
        # v9 §8: в /glagol/token query device_id — ЦЕЛЬ (токен другого устройства),
        # вызывающий определяется заголовками; цель resolve-only (не регистрируется
        # как наблюдение вызывающего). Вызывающий с заголовками — представление
        # устройства: неизвестный DeviceId регистрируется (без владельца).
        quasar_token_route = canonical_host == 'quasar.yandex.net' and (path or request.path) == '/glagol/token'
        if quasar_token_route:
            device_id = request.query.get('device_id', '')
            caller_id, caller_report = collect_device_id(
                ('header.x-yaquasar-device-id', request.headers.get('X-YaQuasarDeviceId')),
                ('header.x-uprx-device-id', request.headers.get('x-uprx-device-id')))
            caller = runtime.identities.observe(caller_id, source=caller_report['resolved_from'],
                                                ip=self.client_ip(request), register=True) if caller_id else None
            device = runtime.identities.resolve(device_id) if device_id else None
        else:
            # Единый resolver; IP/источник — метаданные наблюдения, не ownership.
            # Любой HTTP-запрос с маркером устройства (заголовки uprx/quasar/ya,
            # JSON X-Ya-Application, query) — представление: неизвестный DeviceId
            # сразу становится строкой реестра (без владельца).
            device_id, id_report = collect_device_id(
                ('header.x-uprx-device-id', request.headers.get('x-uprx-device-id')),
                ('header.x-yaquasar-device-id', request.headers.get('X-YaQuasarDeviceId')),
                ('header.x-ya-device-id', request.headers.get('X-Ya-Device-Id')),
                ('header.x-ya-application.device_id', self.application_device_id(request.headers.get('X-Ya-Application'))),
                ('query.device_id', request.query.get('device_id')))
            if id_report['mismatch']:
                runtime.recent = (runtime.recent + [{'kind': 'http', 'host': host, 'device_id_report': id_report}])[-30:]
                runtime.server_log.log("warning", "http", "Расхождение DeviceId в запросе",
                                       host=host, device_id_report=id_report)
            device = runtime.identities.observe(device_id, source=id_report['resolved_from'], ip=self.client_ip(request),
                                                register=True, trusted=sync_info_route) if device_id else None
        if sync_info_route:
            # заголовки последнего опроса конфига — только в памяти, по SN
            # (кнопка «Получить с оригинального сервера»); в БД/state не пишутся.
            if device is not None:
                self.remember_sync_headers(request, device)
            if upstream is not None and (device or {}).get('state', {}).get('quasar_source') == 'direct':
                return await self.direct_sync_info(request, device, device_id, device['sn'], body, upstream)
        update = await self.handle_update(request, canonical_host, path or request.path, record)
        if update is not None:
            return update
        # каталог приложений — режимы direct/merged/own (единый путь с «Прозрачно»)
        if canonical_host == 'rpc.alice.yandex.net' and (path or request.path) == '/gproxy/get_app_catalog':
            return await self.app_catalog_response(request, canonical_host, path or request.path,
                                                   record=record,
                                                   device_sn=device['sn'] if device else sn,
                                                   device_id=device_id, body=body, started=started)
        # карточка приложения — свои из каталога, чужие живым Яндексом
        if canonical_host == 'rpc.alice.yandex.net' and (path or request.path) == '/gproxy/get_app_info':
            return await self.app_info_response(request, canonical_host, path or request.path,
                                                record=record,
                                                device_sn=device['sn'] if device else sn,
                                                device_id=device_id, body=body, started=started)
        if quasar_token_route:
            builtin = await runtime.quasar.handle(request.method, path or request.path, device, device_id, body,
                                            caller=caller, caller_id=caller_id, client_ip=self.client_ip(request),
                                            platform=request.query.get('platform', ''))
        else:
            builtin = await runtime.quasar.handle(request.method, path or request.path, device, device_id, body,
                                            client_ip=self.client_ip(request),
                                            platform=request.query.get('platform', '')) \
                if canonical_host == 'quasar.yandex.net' else None
        if builtin:
            status, value = builtin
            output = json.dumps(value, ensure_ascii=False).encode()
            headers = {'Content-Type': 'application/json'}
        elif canonical_host == 'clck.yandex.net' and request.method == 'POST' \
                and (path or request.path) in CLCK_JSON_BATCHES:
            # JSON-метрики: массив статусов по длине присланного массива; не массив — 500
            status = 200
            output = clck_json_batch(body)
            headers = {'Content-Type': 'application/json'}
            if output is None:
                status, output, headers = 500, b'', {'Content-Type': 'text/plain'}
        elif canonical_host == 'scbh.yandex.net' and request.method in ('GET', 'HEAD') \
                and (path or request.path) == '/generate_204':
            # Проверка доступности: 204 + время старта ответа (микросекунды, как у образца)
            status, output, headers = 204, b'', {'X-Start-Time': str(time.time_ns() // 1000)}
        elif canonical_host == 'startup.mobile.yandex.net' and request.method == 'GET' \
                and (path or request.path) == '/analytics/startup':
            # Стартовая телеметрия: содержательный ответ (хосты — как у Яндекса, до них
            # колонка добирается DNS-алиасами владельца); hash/uuid — одноразовые
            status = 200
            from .quasar_rules import local_domain
            output = json.dumps(startup_payload(local_domain(runtime) if route_mode in ("emulate", "hybrid") else ""),
                                ensure_ascii=False).encode()
            headers = {'Content-Type': 'application/json'}
        elif canonical_host == 'rpc.alice.yandex.net' and request.method == 'POST' \
                and (path or request.path) == '/ats_client/register_user':
            # Регистрация клиента ATS (телефонные вызовы): настоящий сервер отвечает
            # 208 «уже зарегистрирован» + protobuf (поле 1 — uid пользователя строкой);
            # у эмулятора — её пользователь реестра (владелец устройства), без владельца
            # поле пустое. Один и тот же ответ на настоящем имени и на локальном домене
            # (system_config.arpc_client.server_url).
            status = 208
            output = protobuf_string_field((device or {}).get('user_id') or '')
            headers = {'Content-Type': 'application/x-protobuf'}
        elif screensaver_settings.handles(canonical_host, request.method, path or request.path):
            # Заставки (gproxy): выбор коллекций фонов хранится в состоянии устройства
            # и зеркалится в GET — как у настоящего сервера; stateful-маршрут, каталог
            # эндпоинтов не затеняет
            status, output, headers = screensaver_settings.answer(
                runtime, device['sn'] if device else sn,
                request.method, path or request.path, body)
        elif (endpoint := runtime.endpoints.find(canonical_host, request.method, path or request.path)) is not None \
                and endpoint.get("enabled"):
            # каталог эндпоинтов: захваченный ответ или динамический шаблон
            # ({{device_id}}, {{client_ip}}, {{now}}… — endpoints.TOKENS);
            # приоритетнее фолбэка, но не затеняет builtin и обработчики
            from .endpoints import request_context
            context = request_context({
                "device_id": request.query.get("device_id", ""),
                "platform": request.query.get("platform", ""),
                "client_ip": self.client_ip(request),
                "host": canonical_host, "method": request.method, "path": path or request.path})
            scripted = await self._endpoint_script(endpoint, request, canonical_host, path or request.path,
                                                   body, device, device_id) if endpoint.get("mode") == "script" else None
            if scripted is None:
                status, output, content_type = runtime.endpoints.serve(endpoint, context)
                headers = {"Content-Type": content_type}
            else:
                status, output, headers = scripted
            runtime.recent = (runtime.recent + [{"kind": "endpoint", "id": endpoint["id"],
                                                 "host": canonical_host, "method": request.method,
                                                 "path": path or request.path}])[-30:]
        else:
            # Маршрут не поддержан локально (builtin/эндпоинт): честный 404.
            # Реестр «трёх состояний» удалён — реплей закрывает каталог эндпоинтов,
            # «прозрачность» конкретного маршрута заменяется режимами маршрута.
            catalog_covered = canonical_host == 'rpc.alice.yandex.net' and (path or request.path) == '/gproxy/get_app_catalog'
            miss_args = (canonical_host, request.method, path or request.path, request.query_string,
                         body, request.headers.get('Content-Type', ''), list(request.headers.items()))
            # встроенные ответы без эндпоинтов (метрики, проверки связи, подсказки,
            # обложки) — до пересылки гибрида и 404; пользовательский эндпоинт перекрывает
            # (каталог ищется выше). В промахи и журнал «Запись» не пишется (шум).
            silencer = None if catalog_covered else await self.builtin_answer(
                request, canonical_host, path or request.path, route_mode)
            if silencer is not None:
                silencer_used = True
                status, output, headers = silencer
            elif route_mode == "hybrid" and upstream is not None and not catalog_covered:
                # Вместе: обработчика нет — промах уходит в Яндекс (журнал пишет upstream)
                # и остаётся в «Без ответа» с отметкой «ушёл в Яндекс» (UI — misses.js).
                try:
                    miss_path = path or request.path
                    target = upstream.target_for(request, host=canonical_host, path=miss_path)
                    forwarded = await upstream.serve(
                        request, target, host=canonical_host, path=miss_path,
                        journal=upstream.recording(device['sn'] if device else sn, handled=False),
                        unhandled=True, device_sn=device['sn'] if device else sn, device_id=device_id)
                except Exception as exc:  # noqa: BLE001 — петля/недоступен: честная ошибка колонке
                    runtime.endpoints.note_miss(*miss_args,
                                                forwarded=f"error: {type(exc).__name__}: {exc}"[:200])
                    return web.json_response({"error": "upstream_unavailable",
                                          "detail": str(exc)[:200]}, status=502)
                runtime.endpoints.note_miss(*miss_args, forwarded="upstream")
                return forwarded
            else:
                if not catalog_covered:
                    runtime.endpoints.note_miss(*miss_args)
                output = b'{"error":"emulator_handler_not_found"}'
                headers, status = {"Content-Type": "application/json"}, 404
        original_output = output
        if record:
            record({"request_original": body, "request_sent": body, "response_original": original_output, "response_sent": output},
                   kind="http", direction="exchange", status=status, size=len(body) + len(output), request_size=len(body), response_size=len(output),
                   headers={"request_original": list(request.headers.items()), "response_original": list(headers.items())}, emulated=True,
                   device_sn=device['sn'] if device else None, user_id=device.get('user_id') if device else None)
        if quasar_token_route:  # вызывающий — по заголовкам; device — цель токена
            journal_sn, journal_id = (caller['sn'] if caller else None), caller_id or None
        else:
            journal_sn, journal_id = (device['sn'] if device else sn), device_id
        if not silencer_used:  # встроенные ответы — без записи в журнал трафика
            self.journal_emulated(request, canonical_host, path or request.path, started, journal_sn, journal_id,
                                  body, status, headers, output)
        return web.Response(status=status, body=output, headers=headers)
