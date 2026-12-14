"""Адреса колонок: кому фронт и диспетчер отдают соединение эмулятору.

Перехватывается только колонка — адрес, который отметил доверенный канал (тот же
наблюдение, что пишет activity.ip в identity.py: опрос конфига, рукопожатие и sync
голосового канала, запрос обновления), либо оператор из панели. Прочие клиенты — ПК,
телефоны, ещё не опознанная колонка — получают настоящий Яндекс, кроме доменов
опознавания ENTRY_HOSTS: на них колонка представляется (опрос конфига на
quasar.yandex.net; подпись push-канала выдаёт тот же quasar.yandex.net, поэтому сам
канал push.yandex.ru тоже ведёт в эмулятор — с настоящим сервисом локальная подпись
не сходится). Адрес самого сервера — браузер оператора на машине эмулятора — не
колонка: настоящий Яндекс без исключений. Loopback — тесты и панель на самом сервере:
всегда эмулятор.

Детектор — две функции без побочных эффектов: classify(ip) → local | station | other и
intercept(ip, host) → перехватывать ли. Запись — mark() (True, когда адрес только что
стал колонкой; подписчики оповещены — фронт закрывает туннели этого пира) и forget().
Хранение — meta StateStore, переживает перезапуск. У колонки один адрес: новый адрес
устройства убирает прежний. Запись живёт STATION_IP_TTL_S после последнего опознания,
ручная — без срока.
"""
from __future__ import annotations

import ipaddress
import json
import time

from .server_log import log_event
from .upstream.resolver import local_addresses

META_KEY = "station_peers"
# Домены опознавания: неопознанный клиент получает здесь эмулятор, на остальных — настоящий Яндекс
ENTRY_HOSTS = ("quasar.yandex.net", "push.yandex.ru")
STATION_IP_TTL_S = 24 * 3600
SAVE_EVERY_S = 600

LOCAL, STATION, OTHER = "local", "station", "other"

_own_addresses = None


def normalize(ip):
    """Канонический текст IP-адреса: IPv4-mapped IPv6 свёрнут в IPv4, зона интерфейса и
    скобки отброшены. Не адрес — пустая строка."""
    text = str(ip or "").strip()
    if text.startswith("["):
        text = text[1:].split("]", 1)[0]
    text = text.split("%", 1)[0]
    try:
        parsed = ipaddress.ip_address(text)
    except ValueError:
        return ""
    if parsed.version == 6:
        parsed = parsed.ipv4_mapped or parsed
    return str(parsed)


def _host(name):
    return str(name or "").strip().strip(".").lower()


def own_addresses():
    """Адреса самого сервера без loopback (upstream.resolver.local_addresses), канонический вид:
    браузер оператора на машине эмулятора подключается с такого адреса."""
    global _own_addresses
    if _own_addresses is None:
        _own_addresses = frozenset(text for text in (normalize(item) for item in local_addresses())
                                   if text and not ipaddress.ip_address(text).is_loopback)
    return _own_addresses


class StationPeers:
    """Реестр адресов колонок и детектор «колонка или посторонний трафик»."""

    def __init__(self, store=None):
        self.store = store
        self._entries = self._load()
        self._listeners = []
        self._saved = time.time()

    def _load(self):
        raw = self.store.meta(META_KEY) if self.store is not None else None
        try:
            value = json.loads(raw) if raw else {}
        except ValueError:
            value = {}
        entries = {}
        for ip, item in value.items() if isinstance(value, dict) else ():
            address = normalize(ip)
            if address and isinstance(item, dict):
                entries[address] = {key: item[key] for key in
                                    ('sn', 'device_id', 'source', 'first', 'last', 'manual') if key in item}
        return entries

    def _save(self, now, force=False):
        if self.store is None or (not force and now - self._saved < SAVE_EVERY_S):
            return
        self._saved = now
        self.store.set_meta(META_KEY, json.dumps(self._entries, ensure_ascii=False))

    def _fresh(self, ip, now=None):
        item = self._entries.get(ip)
        if not item:
            return False
        return bool(item.get('manual')) or (now or time.time()) - float(item.get('last') or 0) <= STATION_IP_TTL_S

    def classify(self, ip):
        """local — loopback (тесты, панель на самом сервере); station — адрес колонки;
        other — все прочие, включая адрес самого сервера."""
        text = normalize(ip)
        if not text:
            return OTHER
        if ipaddress.ip_address(text).is_loopback:
            return LOCAL
        return STATION if self._fresh(text) else OTHER

    @staticmethod
    def entry_hosts(aliases=None):
        """Домены опознавания — сами и их алиасы (settings.aliases: имя → настоящий хост)."""
        names = set(ENTRY_HOSTS)
        for name, target in (aliases or {}).items():
            if _host(target) in ENTRY_HOSTS:
                names.add(_host(name))
        return names

    def intercept(self, ip, host, aliases=None):
        """Перехватывать ли соединение с адреса ip к хосту host (SNI или Host без порта).
        Адреса нет, loopback или колонка — эмулятор; адрес самого сервера — настоящий
        Яндекс без исключений; прочие — эмулятор только на доменах опознавания."""
        text = normalize(ip)
        if not text:
            return True
        if self.classify(text) != OTHER:
            return True
        if text in own_addresses():
            return False
        return _host(host) in self.entry_hosts(aliases)

    def mark(self, ip, sn=None, device_id=None, source=None, manual=False):
        """Адрес — колонка: его отметил доверенный канал (identity.observe) или оператор
        (manual — без срока). True — адрес только что стал колонкой (был новым или
        просроченным): подписчики оповещены. Loopback не хранится — он всегда эмулятор."""
        text = normalize(ip)
        if not text or self.classify(text) == LOCAL:
            return False
        now = time.time()
        old = self._entries.get(text)
        was = self._fresh(text, now)
        item = dict(old or {'first': now, 'manual': False})
        item.update({'sn': sn or item.get('sn'), 'device_id': device_id or item.get('device_id'),
                     'source': source or item.get('source'), 'last': now,
                     'manual': manual or bool(item.get('manual'))})
        self._entries[text] = item
        # у колонки один адрес: новый убирает прежний (ручные записи — нет)
        stale = [other for other, entry in self._entries.items()
                 if other != text and sn and entry.get('sn') == sn and not entry.get('manual')]
        for other in stale:
            del self._entries[other]
        if not was:
            log_event("info", "tls", "Адрес опознан как колонка — перехват включён",
                      ip=text, device_sn=sn, by=source or 'manual')
            for listener in list(self._listeners):
                listener(text)
        self._save(now, force=not was or bool(stale))
        return not was

    def forget(self, ip):
        """Адрес больше не колонка. True — запись была."""
        text = normalize(ip)
        if self._entries.pop(text, None) is None:
            return False
        self._save(time.time(), force=True)
        return True

    def entries(self):
        """Записи реестра для панели: [{ip, sn, device_id, source, first, last, manual}]."""
        now = time.time()
        return [{'ip': ip, **entry} for ip, entry in sorted(self._entries.items()) if self._fresh(ip, now)]

    def subscribe(self, listener):
        """listener(ip) — адрес только что стал колонкой (в потоке событий, синхронно)."""
        self._listeners.append(listener)

    def unsubscribe(self, listener):
        if listener in self._listeners:
            self._listeners.remove(listener)
