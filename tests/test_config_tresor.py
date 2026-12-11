import sys
import types

from wsdatev import config


def test_langes_geheimnis_wird_verteilt_und_zusammengesetzt(monkeypatch):
    speicher = {}

    class C:
        def __init__(self, u, p):
            self.username, self.password = u, p

    kr = types.SimpleNamespace(
        get_credential=lambda s, u: C(*speicher[s]) if s in speicher else None,
        set_password=lambda s, u, p: speicher.__setitem__(s, (u, p)),
        delete_password=lambda s, u: speicher.pop(s))
    monkeypatch.setitem(sys.modules, "keyring", kr)
    speicher["wsdatev-ebay"] = ("x", "altes")
    geheim = "v^1.1#" + "a" * 2400
    assert config.speichere_credential("wsdatev-ebay", "wolffstore_gmbh", geheim) == 3
    assert all(len(p) <= 1010 for _, p in speicher.values())
    c = config.get_credential("wsdatev-ebay")
    assert c.password == geheim and c.user == "wolffstore_gmbh"
    assert config.speichere_credential("wsdatev-ebay", "wolffstore_gmbh", "kurz") == 1
    assert set(speicher) == {"wsdatev-ebay"} and config.get_credential("wsdatev-ebay").password == "kurz"
