from wsdatev import cli


def test_monat_fuehrt_module_aus_und_protokolliert(tmp_path, monkeypatch):
    aufgerufen = []

    def fake(name, rc=0):
        def f(args):
            aufgerufen.append((name, args.ziel.name if getattr(args, "ziel", None) else None))
            if name == "paypal":
                raise RuntimeError("kein Netz")
            print(f"{name} fertig")
            return rc
        return f

    for n in ("vk", "amazon", "paypal", "otto", "mollie", "shopify", "ebay"):
        monkeypatch.setattr(cli, f"_export_{n}", fake(n))
    monkeypatch.setattr(cli, "_abruf", fake("abruf"))
    rc = cli.main(["monat", "--monat", "2026-10", "--teil", "2", "--otto-datei", "k.csv", "--ziel", str(tmp_path)])
    assert [a[0] for a in aufgerufen] == ["vk", "amazon", "abruf", "paypal", "abruf", "mollie", "abruf", "shopify", "abruf", "ebay", "otto"]
    assert rc == 1
    p = (tmp_path / "protokoll.txt").read_text(encoding="utf-8")
    assert "PayPal: ABGEBROCHEN" in p and "OTTO: OK" in p and "otto fertig" in p

    aufgerufen.clear()
    assert cli.main(["monat", "--monat", "2026-10", "--teil", "1", "--ziel", str(tmp_path)]) == 0
    assert aufgerufen == [("vk", "EXTF_VK_2026-10_T1.csv")]
