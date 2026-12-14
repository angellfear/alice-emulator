"""Фронт TLS-порта: SNI решает — эмулятор или слепой туннель.

Слушатель публичного TLS-порта — сырой TCP. На каждое соединение читается
ClientHello (до 32 КиБ, без расшифровки), из него — SNI:

- имени нет, оно литеральный IP/.local (публично не резолвится) или это обслуживаемый
  домен — соединение целиком передаётся внутреннему aiohttp-слушателю с тем же
  ssl_context (сплайс, накопленные байты идут первыми, ничего не теряется).
  Обслуживаемые (server_config): обязательные (quasar.yandex.net, rpc.alice.yandex.net,
  uniproxy.alice.yandex.net; непокрытый сертификатом обязательный отклоняется — иначе
  эмуляция молча подменяется настоящим облаком), дополнительные для офлайн и
  приватности из OPTIONAL_DOMAINS, кроме выключенных (serve_off), и пользовательский
  список serve_extra — каждый при покрытии DNS-SAN листового сертификата (wildcard
  ровно на один уровень — как проверяет сам TLS); сертификат не читается — всё сплайсом;
- хосты авторизации (passport.yandex.ru, oauth.yandex.ru, суффиксы
  .passport.yandex.ru/.passport.yandex.net) — всегда слепой туннель в Яндекс,
  до проверки списков и независимо от front_uncovered (даже block): вход и привязка
  аккаунта идут только в настоящий Яндекс — экран входа на колонке WebView паспорта,
  Chromium отвергает наш сертификат (net_error -213);
- иначе (домен не обслуживается — не в списках, выключен или не покрыт — например
  strm-хосты музыки) — по настроенному front_uncovered (режим и списки читаются живьём
  из server.json на каждое соединение, применяются без перезапуска): "tunnel" (по
  умолчанию) — слепой TCP-туннель к настоящему адресу хоста: A-записи у внешних DNS
  (настройка server.json front_dns, aiodns), порт тот же; настоящий TLS с настоящим
  сертификатом, содержимое фронту не видно. Адрес самого сервера в адреса туннеля не
  попадает (защита от петли — upstream.resolver.local_addresses). "block" — все
  необслуживаемые отклоняются: соединение закрывается сразу после чтения SNI, TLS
  не состоялся.
- колонка или посторонний клиент: адрес соединения сверяется с реестром адресов колонок
  (station_peers). Обслуживаемый домен отдаётся эмулятору только колонке и loopback;
  ещё не опознанный клиент получает эмулятор на доменах опознавания (quasar.yandex.net,
  push.yandex.ru) — там колонка представляется; прочим (ПК, телефоны, браузер на самом
  сервере) — настоящий Яндекс туннелем, как доменам вне сертификата. Когда адрес
  опознан как колонка, его открытые туннели закрываются: переподключение идёт эмулятору.
- каждое необслуживаемое имя фиксируется в Front.seen (имя → счётчик, в памяти с запуска
  фронта) — наружу через runtime.front_observed (api/server-front, «Дополнительно → Сервер»).

Реальный адрес колонки сохраняется таблицей peers (исходящий сокет сплайса →
оригинальный пир); dispatcher.client_ip получает его через runtime.client_peer.
События — в журнал сервера: туннель по домену (повторы склеивает журнал, адрес — в
detail) — предупреждение, кроме ожидаемых потоков музыки поставщика (storage/strm:
EXPECTED_TUNNEL_HOSTS/SUFFIXES) — для них info и общий шаблон домена в сообщении
(strm-mar-NNN и т.п. меняется на каждый трек — иначе каждый NNN была бы своя запись),
хосты авторизации — тоже info (ожидаемый туннель в Яндекс), туннель для клиента
не колонки — info («Клиент не колонка», адрес клиента в detail; в замеченных домен
не отмечается), предупреждение об отклонении непокрытого домена (режим в detail), ошибка открытия
туннеля, старт фронта. Перенесено из реализаций фронтов прежних установок (dns_names_in_cert,
cert_covers, разбор ClientHello, сплайс и помпа) и переписано под запуск
эмулятора: одна конфигурация из server.json, журнал, защиты.
"""
from __future__ import annotations

import asyncio
import datetime
import ipaddress
import logging

from . import server_config
from .server_log import log_event
from .station_peers import normalize
from .upstream.resolver import local_addresses

log = logging.getLogger(__name__)

MAX_PEEK = 32768
PUMP_CHUNK = 65536
CONNECT_TIMEOUT_S = 10
IDLE_TIMEOUT_S = 300  # простой туннеля/сплайса дольше пяти минут — соединение закрыто
DEFAULT_DNS = ("8.8.8.8", "1.1.1.1")
LOCAL_SUFFIXES = (".local", ".lan", ".home", ".localdomain")


def panel_host(name, local_domain=""):
    """Хост браузера оператора: loopback, имя локальной сети (.local/.lan/.home/
    .localdomain) или локальный домен. Прочие хосты — станция и её API: их корень
    прозрачен (эндпоинты, legacy-цепочка, 404)."""
    name = str(name or "").lower().strip()
    if name.startswith("["):  # литерал IPv6 с портом: [::1]:8080
        name = name[1:].split("]", 1)[0]
    elif name.count(":") == 1:
        name = name.split(":", 1)[0]  # имя или IPv4 с портом
    name = name.strip(".")
    return (name in ("127.0.0.1", "localhost", "::1")
            or name.endswith(LOCAL_SUFFIXES)
            or (bool(local_domain) and name == local_domain))
# Потоки музыки поставщика качаются колонкой напрямую (storage/strm) — туннель для них
# штатный путь, не ошибка: уровень info, имя в сообщении — шаблон (strm-mar-NNN и т.п.
# меняется на каждый трек), чтобы повторы склеивал журнал (не по записи на NNN).
EXPECTED_TUNNEL_SUFFIXES = (".strm.yandex.net",)
EXPECTED_TUNNEL_HOSTS = ("storage.yandex.net",)
# Хосты авторизации — всегда слепой туннель в Яндекс, до проверки списков и
# независимо от front_uncovered (даже block): экран входа на колонке —
# WebView паспорта, Chromium отвергает наш сертификат (net_error -213) — подменить
# эти хосты нельзя, эмулятор в авторизацию не вмешивается.
AUTH_HOSTS = ("passport.yandex.ru", "oauth.yandex.ru")
AUTH_SUFFIXES = (".passport.yandex.ru", ".passport.yandex.net")


def is_auth_host(name):
    """Хост авторизации (паспорт/oauth) — соединение всегда идёт настоящему Яндексу."""
    return name in AUTH_HOSTS or name.endswith(AUTH_SUFFIXES)


def _tunnel_log_name(name):
    """Домен для сообщения журнала: ожидаемые потоковые — общий шаблон, иначе само имя."""
    if name in EXPECTED_TUNNEL_HOSTS:
        return name
    for suffix in EXPECTED_TUNNEL_SUFFIXES:
        if name.endswith(suffix):
            return "*" + suffix
    return name


def dns_names_in_cert(cert_path) -> tuple:
    """DNS-SAN первого (листового) PEM-сертификата файла; не читается — пусто (всё сплайсом)."""
    try:
        from cryptography import x509
        raw = open(cert_path, "rb").read()
        start = raw.find(b"-----BEGIN CERTIFICATE-----")
        end = raw.find(b"-----END CERTIFICATE-----")
        cert = x509.load_pem_x509_certificate(raw[start:end + 25])
        sans = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        return tuple(v.lower() for v in sans.get_values_for_type(x509.DNSName))
    except Exception:
        log.warning("Не удалось прочитать SAN сертификата %s", cert_path, exc_info=True)
        return ()


def cert_covers(host: str, names: tuple) -> bool:
    """Покрытие имени SAN-списком (RFC 6125: wildcard ровно на один уровень)."""
    host = host.lower().strip(".")
    for name in names:
        name = name.strip(".")
        if name == host:
            return True
        if name.startswith("*.") and host.endswith(name[1:]) and "." not in host[: -len(name) + 1]:
            return True
    return False


async def peek_tls_sni(reader):
    """Буферизовать ClientHello; → (sni|None, накопленные байты)."""
    data = b""
    while True:
        chunk = await reader.read(4096)
        if not chunk:
            return None, data
        data += chunk
        if len(data) >= 5 and (data[0] != 0x16 or int.from_bytes(data[3:5], "big") + 5 <= len(data)):
            break
        if len(data) > MAX_PEEK:
            break
    if len(data) < 5 or data[0] != 0x16:
        return None, data
    hello = data[5:5 + int.from_bytes(data[3:5], "big")]
    try:
        if not hello or hello[0] != 0x01:
            return None, data
        p = 4 + 2 + 32  # заголовок handshake (1+3) + legacy_version + random
        p += 1 + hello[p]  # session id
        p += 2 + int.from_bytes(hello[p:p + 2], "big")  # cipher suites
        p += 1 + hello[p]  # compression methods
        p += 2  # длина списка расширений
        while p + 4 <= len(hello):
            etype = int.from_bytes(hello[p:p + 2], "big")
            length = int.from_bytes(hello[p + 2:p + 4], "big")
            body = hello[p + 4:p + 4 + length]
            p += 4 + length
            if etype != 0x0000:  # server_name
                continue
            end = 2 + int.from_bytes(body[0:2], "big") if len(body) >= 2 else 0
            q = 2
            while q + 3 <= end:
                ntype, nlen = body[q], int.from_bytes(body[q + 1:q + 3], "big")
                if ntype == 0:
                    return body[q + 3:q + 3 + nlen].decode("idna").lower(), data
                q += 3 + nlen
    except IndexError:
        pass
    return None, data


class Front:
    """Публичный TLS-порт: SNI → сплайс в aiohttp (TLS терминирует он) или туннель."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.peers = {}  # (исходящий ip, исходящий порт, внутренний порт) → оригинальный пир
        self.connections = set()
        self.tunnels = {}  # host → число туннелей (для статуса/журнала)
        self.tunnel_peers = {}  # адрес клиента не колонки → {(сокет клиента, сокет туннеля)} — закрываются при опознании
        self.stations = None  # реестр адресов колонок (station_peers.StationPeers) — внедряет start()
        self.local_domain = ""  # server.json local_domain, обновляется в _policy
        self.seen = {}  # домены вне обслуживаемых с запуска фронта: host → {"count", "first"}
        self._server = None
        self._tasks = set()  # задачи _connection: stop() отменяет их, ничего не дожидаясь

    def client_peer(self, request):
        """Оригинальный адрес колонки по таблице (dispatcher.client_ip через runtime.client_peer)."""
        transport = request.transport
        if transport is None:
            return None
        peer = transport.get_extra_info("peername")
        local = transport.get_extra_info("sockname")
        if not peer or not local:
            return None
        return self.peers.get((peer[0], peer[1], local[1]))

    async def start(self, host, port, internal_port, cert_path=None, dns_servers=None, station_peers=None):
        """Слушать публичный порт; sans — из листового сертификата, dns — для туннелей,
        station_peers — реестр адресов колонок (нет — фронт обслуживает всех, как колонок).
        Туннель идёт на тот же порт публичного слушателя (443 в бою)."""
        self.sans = dns_names_in_cert(cert_path) if cert_path else ()
        self.internal_port = internal_port
        self.public_port = port
        self.dns_servers = [str(item).strip() for item in (dns_servers or DEFAULT_DNS) if str(item).strip()]
        self.stations = station_peers
        if station_peers is not None:
            station_peers.subscribe(self._station_identified)
        self._server = await asyncio.start_server(self._connection, host, port)
        self.runtime.front_observed = self.seen  # «Дополнительно → Сервер»: список с кнопкой «Добавить»
        self.runtime.front_sans = self.sans  # имена сертификата, которые видит фронт (для того же API)
        log_event("info", "tls", f"Фронт TLS запущен на порту {port}: имён в сертификате {len(self.sans)}",
                  sans=", ".join(self.sans[:8]))
        return self._server

    async def stop(self):
        """Остановка без ожиданий: слушатель закрыт, обработчики отменены — туннель может ждать
        upstream хоть вечно, ожидать его закрытия нельзя (wait_closed ждал бы все соединения)."""
        if self.stations is not None:
            self.stations.unsubscribe(self._station_identified)
        server, self._server = self._server, None
        if server is not None:
            server.close()
        tasks, self._tasks = self._tasks, set()
        for writer in list(self.connections):
            try:
                writer.close()
            except Exception:  # noqa: BLE001
                pass
        while tasks:  # отмена выведет finally в _connection: там закрываются и стороны upstream
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            # соединение, принятое перед остановкой, могло начать обработку во время gather —
            # слушатель уже закрыт, новых не будет: отменяем и его
            tasks, self._tasks = self._tasks, set()
        self.connections.clear()
        self.peers.clear()
        self.tunnel_peers.clear()

    async def _connection(self, reader, writer):
        task = asyncio.current_task()
        if task is not None:
            self._tasks.add(task)
        self.connections.add(writer)
        peer_key = None
        peer_ip = None
        upstream_reader = upstream_writer = None
        try:
            name, buffered = await peek_tls_sni(reader)
            if name is None and not buffered.startswith(b"\x16"):
                return  # не TLS (не handshake-запись) — тихо закрыть: handshake колонки не состоялся
            peer = writer.get_extra_info("peername")
            peer_ip = normalize(peer[0]) if peer else ""
            # TLS без SNI — тоже эмулятор: сертификат по умолчанию
            mode, off, extra = self._policy()
            decision = self._decision(name, mode, off, extra, peer_ip)
            # колонке этот домен отдал бы эмулятор, а клиент не колонка — настоящий Яндекс
            bypass = decision != "splice" and self._decision(name, mode, off, extra) == "splice"
            if decision == "block":
                if not bypass and not is_auth_host(name):
                    self._note_seen(name)
                log_event("warning", "tls", f"Домен {name} не обслуживается — соединение отклонено",
                          host=name, mode=mode)
                return  # TLS не состоялся; поток закроет finally
            if decision == "splice":
                upstream_reader, upstream_writer = await asyncio.open_connection(
                    "127.0.0.1", self.internal_port, limit=PUMP_CHUNK * 4)
                outgoing = upstream_writer.get_extra_info("sockname")
                original = writer.get_extra_info("peername")
                if outgoing and original:
                    peer_key = (outgoing[0], outgoing[1], self.internal_port)
                    self.peers[peer_key] = original  # реальный адрес колонки для dispatcher.client_ip
            else:
                if not bypass and not is_auth_host(name):
                    # хосты авторизации обходят политику (туннель всегда) — «вне
                    # обслуживаемых» их не отмечаем: в пользовательский список их добавлять не нужно
                    self._note_seen(name)
                upstream_reader, upstream_writer = await self._tunnel(
                    name, client=peer_ip if bypass else None)
                if upstream_writer is None:
                    return  # причина уже в журнале
                if bypass:
                    self.tunnel_peers.setdefault(peer_ip, set()).add((writer, upstream_writer))
            upstream_writer.write(buffered)
            await upstream_writer.drain()
            await asyncio.gather(self._pump(reader, upstream_writer), self._pump(upstream_reader, writer))
        except (ConnectionError, asyncio.TimeoutError, OSError):
            log.debug("Фронт: соединение оборвалось", exc_info=True)
        finally:
            if peer_key is not None:
                self.peers.pop(peer_key, None)
            self._forget_tunnel(peer_ip, writer)
            for stream in (writer, upstream_writer):
                if stream is None:
                    continue
                try:
                    stream.close()
                except Exception:  # noqa: BLE001
                    pass
            self.connections.discard(writer)
            if task is not None:
                self._tasks.discard(task)

    def _policy(self):
        """Режим и списки обслуживаемых — живьём из server.json: применяются без перезапуска."""
        config = server_config.load(self.runtime.directory)
        self.local_domain = config.get("local_domain") or ""  # имя эмулятора в сети — всегда сплайсом
        return (config.get("front_uncovered") or "tunnel",
                tuple(config.get("serve_off") or ()),
                tuple(config.get("serve_extra") or ()))

    def _decision(self, name, mode, off, extra, peer=None):
        """Сплайс — то, что эмулятор обслуживает: отсутствие SNI, IP, `.local`, обязательные
        домены (непокрытый сертификатом обязательный отклоняется — иначе эмуляция молча
        подменяется настоящим облаком), включённые дополнительные и пользовательский список
        (при покрытии сертификатом). Прочее — по front_uncovered: "tunnel" | "block".
        peer — адрес клиента: не колонка (station_peers) получает настоящий Яндекс и на
        обслуживаемом домене, кроме доменов опознавания; None — решает как для колонки."""
        if not name:
            return "splice"  # SNI нет — решает aiohttp (сертификат по умолчанию)
        try:
            ipaddress.ip_address(name)
            return "splice"  # литеральный IP публично не резолвится
        except ValueError:
            pass
        if name.endswith(LOCAL_SUFFIXES) or name == self.local_domain:
            return "splice"
        if is_auth_host(name):
            return "tunnel"  # хосты авторизации — всегда настоящий Яндекс
        if not self.sans:
            return "splice"  # сертификат не читается — всё сплайсом
        covered = cert_covers(name, self.sans)
        passthrough = "block" if mode == "block" else "tunnel"
        if peer is not None and self.stations is not None \
                and not self.stations.intercept(peer, name, self._aliases()):
            return passthrough  # не колонка — настоящий Яндекс
        if name in server_config.MANDATORY_DOMAINS:
            return "splice" if covered else "block"
        if covered and ((name in server_config.OPTIONAL_DOMAINS and name not in off)
                        or name in extra):
            return "splice"
        return passthrough

    def _aliases(self):
        """Алиасы хостов настроек (имя → настоящий хост): алиас домена опознавания — тоже вход."""
        value = self.runtime.settings.get("aliases") if self.runtime is not None else None
        return value if isinstance(value, dict) else {}

    def _forget_tunnel(self, peer_ip, writer):
        pairs = self.tunnel_peers.get(peer_ip)
        if pairs is None:
            return
        for pair in [pair for pair in pairs if writer in pair]:  # копия: множество правится в цикле
            pairs.discard(pair)
        if not pairs:
            self.tunnel_peers.pop(peer_ip, None)

    def _station_identified(self, ip):
        """Адрес опознан как колонка (station_peers): его открытые туннели к настоящему Яндексу
        закрываются — переподключение колонки уже придёт эмулятору."""
        for client, tunnel in self.tunnel_peers.pop(ip, ()):
            for stream in (client, tunnel):
                try:
                    stream.close()
                except Exception:  # noqa: BLE001
                    pass

    def _note_seen(self, name):
        """Зафиксировать необслуживаемый домен: api/server-front покажет его с кнопкой
        «Добавить» в пользовательский список обслуживаемых."""
        entry = self.seen.setdefault(name, {"count": 0, "first": datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec="seconds")})
        entry["count"] += 1

    async def _tunnel(self, name, client=None):
        """Слепой туннель к настоящему адресу: внешний DNS, защита от петли, таймауты.
        client — адрес клиента не колонки: событие журнала info вместо предупреждения
        о необслуживаемом домене (домен обслуживается — просто не для этого клиента)."""
        try:
            answers = await self._resolve(name)
        except Exception as exc:  # noqa: BLE001 — DNS не ответил
            log_event("error", "tls", f"Туннель к {name} не открылся: DNS не ответил",
                      host=name, error=str(exc)[:200])
            return None, None
        ips = [ip for ip in answers if ip not in local_addresses()]  # петля: свой адрес не используется
        if not ips:
            log_event("error", "tls", f"Туннель к {name} не открылся: адресов нет (защита от петли)", host=name)
            return None, None
        for ip in ips:
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(ip, self.public_port, limit=PUMP_CHUNK * 4), CONNECT_TIMEOUT_S)
            except (OSError, asyncio.TimeoutError) as exc:
                log_event("error", "tls", f"Туннель к {name} не открылся: соединение не прошло",
                          host=name, ip=ip, error=str(exc)[:200])
                continue
            self.tunnels[name] = self.tunnels.get(name, 0) + 1
            if is_auth_host(name):  # ожидаемый туннель: политика/сертификат тут ни при чём
                log_event("info", "tls", f"Домен {name} — хост авторизации: соединение идёт настоящему Яндексу",
                          host=name, ip=ip)
                return reader, writer
            if client:
                log_event("info", "tls", f"Клиент не колонка — соединение к {name} идёт настоящему Яндексу",
                          host=name, ip=ip, client=client)
                return reader, writer
            expected = name in EXPECTED_TUNNEL_HOSTS or name.endswith(EXPECTED_TUNNEL_SUFFIXES)
            level = "info" if expected else "warning"
            log_name = _tunnel_log_name(name)
            log_event(level, "tls", f"Домен {log_name} не обслуживается — соединение идёт туннелем",
                      host=name, ip=ip)
            return reader, writer
        return None, None

    async def _resolve(self, name):
        """A-записи у внешних DNS (aiodns); фильтр петли — в _tunnel."""
        import aiodns
        resolver = aiodns.DNSResolver(nameservers=self.dns_servers or list(DEFAULT_DNS), timeout=2)
        try:
            records = await resolver.query(name, "A")
        finally:
            resolver.cancel()
        return [record.host for record in records]

    @staticmethod
    async def _pump(reader, writer):
        """Байт-в-байт в обе стороны; простой дольше IDLE_TIMEOUT_S закрывает пару."""
        try:
            while True:
                try:
                    chunk = await asyncio.wait_for(reader.read(PUMP_CHUNK), IDLE_TIMEOUT_S)
                except asyncio.TimeoutError:
                    break
                if not chunk:
                    break
                writer.write(chunk)
                await writer.drain()
        except (ConnectionError, OSError):
            pass
        finally:
            try:
                if writer.can_write_eof():
                    writer.write_eof()
            except Exception:  # noqa: BLE001
                pass
