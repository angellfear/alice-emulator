"""Реестр адресов колонок и детектор «колонка или посторонний трафик» (station_peers).

Адреса фиктивные: колонки — 192.0.2.0/24, прочие клиенты — 198.51.100.0/24,
адрес самого сервера — 203.0.113.0/24 (подменяется: в тесте набор адресов сервера машины непредсказуем).
"""
import time

from server_emulator import station_peers
from server_emulator.identity import IdentityRegistry
from server_emulator.state_store import StateStore
from server_emulator.station_peers import (ENTRY_HOSTS, LOCAL, OTHER, STATION, STATION_IP_TTL_S,
                                           StationPeers, normalize)

STATION_IP = "192.0.2.10"
STATION_IP_2 = "192.0.2.11"
PC_IP = "198.51.100.20"
SELF_IP = "203.0.113.30"


def make_peers(tmp_path):
    store = StateStore(tmp_path / "emulator.sqlite3")
    return StationPeers(store), store


def test_normalize():
    assert normalize("192.0.2.10") == "192.0.2.10"
    assert normalize("::ffff:192.0.2.10") == "192.0.2.10"  # IPv4-mapped IPv6 с двухстекового слушателя
    assert normalize("fe80::1%12") == "fe80::1"
    assert normalize("[::1]:443") == "::1"
    assert normalize(" 2001:db8::1 ") == "2001:db8::1"
    assert normalize("не адрес") == "" and normalize(None) == "" and normalize("") == ""


def test_classify(tmp_path):
    peers, _store = make_peers(tmp_path)
    assert peers.classify("127.0.0.1") == LOCAL and peers.classify("::1") == LOCAL
    assert peers.classify(STATION_IP) == OTHER and peers.classify(PC_IP) == OTHER
    assert peers.classify("") == OTHER and peers.classify("мусор") == OTHER
    peers.mark(STATION_IP, sn="SN-A")
    assert peers.classify(STATION_IP) == STATION


def test_intercept_rules(tmp_path, monkeypatch):
    """loopback и колонка — эмулятор на любом домене; адрес самого сервера — настоящий Яндекс без
    исключений; прочие — эмулятор только на доменах опознавания."""
    monkeypatch.setattr(station_peers, "_own_addresses", frozenset({SELF_IP}))
    peers, _store = make_peers(tmp_path)
    peers.mark(STATION_IP, sn="SN-A")
    for host in ("iot.quasar.yandex.ru", "rpc.alice.yandex.net", "uniproxy.alice.yandex.net", "sba.yandex.net"):
        assert peers.intercept("127.0.0.1", host) is True
        assert peers.intercept(STATION_IP, host) is True
        assert peers.intercept(PC_IP, host) is False
        assert peers.intercept(SELF_IP, host) is False
    for host in ENTRY_HOSTS:
        assert peers.intercept(PC_IP, host) is True and peers.intercept(SELF_IP, host) is False
    # домен опознавания руками оператора всё же становится колонкой (реестр важнее адреса сервера)
    peers.mark(SELF_IP, sn="SN-B", manual=True)
    assert peers.intercept(SELF_IP, "iot.quasar.yandex.ru") is True
    # адреса нет — отказывать не на чем: эмулятор
    assert peers.intercept("", "iot.quasar.yandex.ru") is True and peers.intercept(None, "x") is True


def test_entry_hosts_include_aliases():
    assert StationPeers.entry_hosts() == set(ENTRY_HOSTS)
    aliases = {"quasar.example.test": "quasar.yandex.net", "push.example.test": "Push.Yandex.RU.",
               "other.example.test": "rpc.alice.yandex.net"}
    assert StationPeers.entry_hosts(aliases) == {ENTRY_HOSTS[0], ENTRY_HOSTS[1],
                                                 "quasar.example.test", "push.example.test"}
    peers = StationPeers()
    assert peers.intercept(PC_IP, "quasar.example.test", aliases) is True
    assert peers.intercept(PC_IP, "other.example.test", aliases) is False


def test_mark_notifies_once_and_keeps_one_address_per_station(tmp_path):
    peers, _store = make_peers(tmp_path)
    noted = []
    peers.subscribe(noted.append)
    assert peers.mark("127.0.0.1", sn="SN-A") is False  # loopback не бывает колонкой
    assert noted == [] and peers.entries() == []
    assert peers.mark(STATION_IP, sn="SN-A", device_id="SN-A", source="query.device_id") is True
    assert peers.mark(STATION_IP, sn="SN-A", source="query.device_id") is False  # уже колонка
    assert noted == [STATION_IP]
    # адрес сменился: прежний ушёл, новый — колонка; подписчик узнал о новом
    assert peers.mark(STATION_IP_2, sn="SN-A", source="query.device_id") is True
    assert noted == [STATION_IP, STATION_IP_2]
    assert [entry["ip"] for entry in peers.entries()] == [STATION_IP_2]
    assert peers.classify(STATION_IP) == OTHER
    # ручная запись чужого устройства на прежнем адресе не затрагивается
    peers.mark(STATION_IP, sn="SN-MANUAL", manual=True)
    peers.mark("192.0.2.12", sn="SN-A")
    assert peers.classify(STATION_IP) == STATION and peers.classify("192.0.2.12") == STATION


def test_storage_ttl_and_forget(tmp_path):
    peers, store = make_peers(tmp_path)
    peers.mark(STATION_IP, sn="SN-A", source="query.device_id")
    peers.mark(STATION_IP_2, sn="SN-M", manual=True)
    # переживает перезапуск: тот же store — другой экземпляр
    restored = StationPeers(store)
    assert restored.classify(STATION_IP) == STATION and restored.classify(STATION_IP_2) == STATION
    entry = next(item for item in restored.entries() if item["ip"] == STATION_IP)
    assert (entry["sn"], entry["source"], entry["manual"]) == ("SN-A", "query.device_id", False)
    # опознание старше срока — адрес больше не колонка; ручная запись срока не имеет
    restored._entries[STATION_IP]["last"] = time.time() - STATION_IP_TTL_S - 1
    assert restored.classify(STATION_IP) == OTHER and restored.classify(STATION_IP_2) == STATION
    assert [item["ip"] for item in restored.entries()] == [STATION_IP_2]
    # просроченный адрес опознаётся как новый: туннели пира закроются
    assert restored.mark(STATION_IP, sn="SN-A") is True
    assert restored.forget(STATION_IP_2) is True and restored.forget(STATION_IP_2) is False
    assert StationPeers(store).classify(STATION_IP_2) == OTHER


def test_trusted_observation_marks_station(tmp_path):
    """Доверенное наблюдение реестра идентичностей (опрос конфига, рукопожатие голосового канала,
    запрос обновления) отмечает адрес колонки — и для только что зарегистрированного устройства;
    обычный HTTP с device_id адрес не отмечает."""
    store = StateStore(tmp_path / "emulator.sqlite3")
    peers = StationPeers(store)
    registry = IdentityRegistry(tmp_path, store, station_peers=peers)
    device = registry.observe("SN-NEW", source="query.device_id", ip=PC_IP, register=True)
    assert device is not None and device["sn"] == "SN-NEW"
    assert registry.activity["SN-NEW"]["ip"] is None and peers.classify(PC_IP) == OTHER
    registry.observe("SN-NEW", source="query.device_id", ip=STATION_IP, register=True, trusted=True)
    assert registry.activity["SN-NEW"]["ip"] == STATION_IP and peers.classify(STATION_IP) == STATION
    registry.observe("SN-NEW", source="header.x-yaquasar-device-id", ip=PC_IP)  # заявка заголовка — не доказательство
    assert registry.activity["SN-NEW"]["ip"] == STATION_IP and peers.classify(PC_IP) == OTHER
    registry.observe("SN-NEW", ip="127.0.0.1", trusted=True)
    assert peers.entries() == [{"ip": STATION_IP, "sn": "SN-NEW", "device_id": "SN-NEW",
                                "source": "query.device_id", "first": peers.entries()[0]["first"],
                                "last": peers.entries()[0]["last"], "manual": False}]
