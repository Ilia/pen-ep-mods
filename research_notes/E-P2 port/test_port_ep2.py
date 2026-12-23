"""Host checks for the E-P2 porter and its scanners (#127 #128 #131-#134). Run (from this folder):
    python3 -I -m pytest -q test_port_ep2.py           (needs the stock files and build/ links of the spec, section 0)
Each per-issue build is pinned by the sha256 of the patched image, so any change to a rule shows up here."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import port_ep2 as p  # noqa: E402


# ---------------------------------------------------------------------------------------------------------------- ids
class TestIds:
    def test_text_ids_follow_the_strings(self):
        for t1, t2 in ((58, 59), (63, 64), (418, 432), (451, 465), (665, 683), (350, 360), (396, 408)):
            assert p.text(t1) == t2
            assert p.TEXTS1[t1] == p.TEXTS2[t2]

    def test_record_less_text_is_refused(self):
        with pytest.raises(p.Unmapped):
            p.text(105)

    def test_setting_by_prm_tag(self):
        assert [p.setting(s) for s in (429, 264, 174, 396, 71)] == [431, 266, 175, 398, 71]

    def test_gui_is_text_plus_58(self):
        assert p.gui(58 + 56) == 59 + 58
        with pytest.raises(p.Unmapped):
            p.gui(10)

    def test_text_ram_table(self):
        assert p.TEXT_RAM == (0xAFE8F234, 0xAFEBF29C)

    def test_image_ids_by_pixels(self):
        assert [p.image(g) for g in (1172, 1176, 1178, 1179, 1389, 1348, 1353, 730)] == \
            [1114, 1118, 1120, 1121, 1286, 1247, 1252, 749]
        with pytest.raises(p.Unmapped):
            p.image(972)                    # the E-P2 picture-mode icons are drawn differently: no twin

    def test_gui_any_classes(self):
        assert p.gui_any(117) == p.gui(117) and p.gui_any(1389) == 1286
        with pytest.raises(p.Unmapped):
            p.gui_any(20)

    def test_elements(self):
        assert [p.element(e) for e in (593, 600, 711, 1539, 4645, 2773)] == [595, 602, 713, 1536, 4779, 2773]


# ------------------------------------------------------------------------------------------------------------ numbering
class TestNumbering:
    def test_xpn21_ops_resolve_to_identical_27_ops(self):
        assert p.ix(3) == 2 and p.ix(140) == 138 and p.ix(429) == 172
        assert p.ix(("v27", 482)) == 482 and p.ix(("ops1", 7)) == 7

    def test_replaced_xpn21_op_gets_an_extra_index(self):
        k = p.ix(2)
        assert k >= p.N27 and "replaced in E-P1 2.7" in p.OPS1[k]["note"]

    def test_bad_names(self):
        for bad in (("v27", p.N27), ("x", 1), ("ops1", len(p.OPS1))):
            with pytest.raises(ValueError):
                p.ix(bad)

    def test_port_resolves_its_name(self):
        assert p.Port(3, 0, None).i == 2 and p.Port(("v27", 5), 0, None).i == 5


# ------------------------------------------------------------------------------------------------------------- registry
class TestRegistry:
    def test_conflicting_answers_refused(self):
        p.addr(0x6F000010, 0x6F000020, "V", "test")
        p.addr(0x6F000010, 0x6F000020, "V", "again")
        with pytest.raises(p.Refused):
            p.addr(0x6F000010, 0x6F000030, "V", "other")
        with pytest.raises(ValueError):
            p.addr(0x6F000014, 0x6F000030, "U", "bad label")

    def test_unknown_address_is_unmapped(self):
        with pytest.raises(p.Unmapped):
            p.T(0x6F000123)

    def test_alias_and_placement(self):
        p.setup_placement()
        assert p.T(0x6F33A080) == 0x6F33DD80 and p.T(0xAF33A080) == 0xAF33DD80 and p.T(0x6F1B1A00) == 0x6F1B1A00

    def test_elem_ptr_votes(self):
        assert p.elem_ptr(0x6F41F8B4) >> 24 == 0x6F
        with pytest.raises(p.Unmapped):
            p.elem_ptr(0x6F000004)


# ------------------------------------------------------------------------------------------------------------- builds
BUILDS = {  # areas -> (ops, sha256 of the patched E-P2 image); the per-issue builds of the specs
    "area_base,area_is": (8, "fda7b6a4c82fbdb601065ded58241acb57661686f590170a547b7c8294fa6ca7"),
    "area_base,area_film,area_filmhook": (119, "1a6bc2f55c3c494946d23e143fe3842cac2fc01e73f0c92831c879245b6e5fd2"),
    "area_base,area_film,area_filmhook,area_exif": (121, "2e80fb490eb87e0370484631428e2b755e139a6a4b2228fb9b3bc88fce2f645d"),
    "area_base,area_aspect": (238, "3d7d95becd19daa69667526ebdf448b978f765d591799f946a0c634434910c90"),
}


@pytest.mark.parametrize("areas", list(BUILDS))
def test_build_pinned(areas):
    import hashlib
    ports = p.collect(areas.split(","))
    spec = p.build_spec(ports, "t", areas.split(","))
    assert p.check_free(ports) == []
    stock = (p.ROOT / "firmware" / p.STOCK2).read_bytes()
    patched, edits = p.make.apply(stock, spec["ops"])
    assert p.make.verify(stock, patched, edits) == []
    assert (len(spec["ops"]), hashlib.sha256(patched).hexdigest()) == BUILDS[areas]


def test_whole_build_refuses_missing_ops():
    with pytest.raises(p.Refused):
        p.collect(None)                   # area_fn / area_sa are not written yet: the whole 2.7 check refuses


class TestBaseIs:
    @classmethod
    def setup_class(cls):
        p.setup_placement()
        import area_base
        cls.ports = {x.i: x for x in area_base.ports() + area_base.ports_is() + area_base.ports_exif()}

    def test_ops(self):
        assert sorted(self.ports) == [0, 1, 2, 138, 139, 149, 150, 171, 172, p.ix(2)]

    def test_startup_stub_targets(self):
        new = self.ports[p.ix(2)].new
        assert (0xAF395BD9).to_bytes(4, "little") in new
        assert 0x6F1B1A00 + 8 + int.from_bytes(new[9:13], "little", signed=True) == 0x6F54DB08

    def test_exif_stub_ctx_offset(self):
        assert (28416).to_bytes(2, "little") in self.ports[172].new[:8]

    def test_is_stub_reads_prm_3151(self):
        assert bytes.fromhex("2c5131") in self.ports[139].new and bytes.fromhex("2c5131") in self.ports[150].new


class TestVignette:
    """#131 section 8: area_vig (the running code is checked by emulator/ep2/artvig-run.mjs)."""

    @classmethod
    def setup_class(cls):
        p.collect(["area_base", "area_film"])
        import area_vig
        cls.v = area_vig
        cls.ports = {x.a2: x for x in area_vig.ports() if x.a2}

    def test_every_site_and_the_module(self):
        assert {a for a, _, _ in self.v.SITES.values()} | {self.v.TEXT, 0x6F1B3E80, 0x6F1B3E84} == set(self.ports)
        assert len(self.ports[self.v.TEXT].new) <= self.v.TEXT_MAX

    def test_site_jumps_stay_whole_instructions(self):
        for name, (a, stock, _) in self.v.SITES.items():
            if stock:
                n = len(stock) // 2
                assert len(self.ports[a].new) == n
                assert sum(len(b) for _, b, _ in p.P2.dis(a, n)) == n                # stock: whole instructions
                assert sum(len(b) for _, b, _ in p.disasm(self.ports[a].new, a, a, a + n)) == n

    def test_module_text(self):
        t = self.v.TEXT
        ins = [x[2] for x in p.disasm(self.ports[t].new, t, t, t + len(self.ports[t].new))]
        assert "call 0x6f1ee567,[],0" in ins and "jmp 0x6f59cfed" in ins                     # header clear, Pin Hole's tail
        assert sum(x.endswith("[d2,d3,a2,a3],52") for x in ins) == 2                          # ts, tg on the 52-byte frame
        assert ins.count("call 0x6f59c9a5,[d2,d3,a2,a3],60") == 2                              # stock preview in both gates
        assert ins.count("movhu (0x6f1b3d00),d1") == 2 and ins.count("movhu (0x6f1b3ac0),d1") == 1

    def test_class_table_entries_go_to_one_stub(self):
        words = {w for a in (0x6F5E53D4, 0x6F5E53F8) for w in struct.unpack("<4I", self.ports[a].new)}
        assert len(words) == 1 and self.v.TEXT < words.pop() < self.v.TEXT + self.v.TEXT_MAX

    def test_data(self):
        assert self.ports[0x6F1B3E80].new == struct.pack("<I", 0x6F305074)
        assert self.v.records(self.ports[0x6F1B3E84].new) == (0x6F1B3AC0, 0x6F1B3D00)

    def test_records_refused(self):
        w = list(struct.unpack("<15I", self.ports[0x6F1B3E84].new))
        for k, x in ((9, w[1]), (3, 0x6F1B0000)):                                             # code 78 not code 69's; not a record
            bad = list(w)
            bad[k] = x
            with pytest.raises(p.Refused):
                self.v.records(struct.pack("<15I", *bad))

    @pytest.mark.parametrize("what", ["site", "class", "frame"])
    def test_another_stock_is_refused(self, what, monkeypatch):
        v = self.v
        if what == "site":
            monkeypatch.setitem(v.SITES, ".hs", (0x6F59CBAE, "0000000000", ""))
        elif what == "class":
            monkeypatch.setitem(v.STOCK_CLASS, 70, 2)
        else:
            monkeypatch.setitem(v.FRAME, 0x6F59D0C2, "ret [d2,d3,a2,a3],48")
        with pytest.raises(p.Refused):
            v.check_stock()

    @pytest.mark.parametrize("change", ["section", "address", "size"])
    def test_a_bad_link_is_refused(self, change, monkeypatch):
        good = self.v.link(0x6F1B3AC0, 0x6F1B3D00)
        a, b = good[".hs"]
        bad = {"section": good | {".x": (0, b"")}, "address": good | {".hs": (a + 1, b)}, "size": good | {".hs": (a, b + b"\xcb")}}
        monkeypatch.setattr(self.v, "link", lambda *_: bad[change])
        with pytest.raises(p.Refused):
            self.v.ports()

    def test_ep2_only_ops(self):
        assert p.ep2_only("vig-s", 0, "again") == ("ops1", p.EP2_ONLY["vig-s"])               # named once
        assert p.emit(self.ports[0x6F59D0CD])["note"].startswith("[E-P2 only, ")
        assert p.emit(self.ports[0x6F59D0CD])["expect"] == "a04ac812a053c80e"


# ----------------------------------------------------------------------------------------------------------- scanners
class TestSdkMap:
    def test_rows(self):
        import sdk_map as s
        r = s.locate(0x6F1C0401, 32)
        assert r["e_p2"] == 0x6F1C1124 and r["conf"] == "V" and "twin" in r["methods"]
        assert s.forms(p.P2, 0x6F1C2CA7) == {("[d2,a2]", 40): 4}
        assert s.map_cell(0x601F349E)["e_p2"] == 0x603F3C62
        assert s.decode_call(p.P2, 0x6F1BB2FB) == (0x6F54DB08, "[]", 4) and s.decode_call(p.P2, 0x6F1BB2FA) is None

    def test_curate_refuses_a_contradiction(self):
        import sdk_map as s
        r = {"name": "fw_plane_show", "conf": "V", "e_p2": 1}
        with pytest.raises(p.Refused):
            s.curate(r)
        r = {"name": "fw_task_create", "conf": "U", "e_p2": None, "callers_e_p1": 83}
        assert s.curate(r)["conf"] == "U"


class TestMenuMap:
    def test_sites(self):
        import menu_map as m
        rows = {r[0]: m.map_site(*r) for r in m.SITES if r[0] in ("hget", "hlink", "hwga", "END_IMM", "OP52_REF")}
        assert rows["hget"]["e_p2"] == 0x6F373A3A and rows["hget"]["bytes_e_p2"] == "83"
        assert rows["hlink"]["e_p2"] == 0x6F3C490A and "289" in rows["hlink"]["text_e_p2"]
        assert rows["hwga"]["e_p2"] == 0x6F3C3CDC and rows["hwga"]["conf"] == "I"
        assert rows["END_IMM"]["e_p2"] == 0x6F1BB2D2 and rows["END_IMM"]["conf"] == "I"
        assert rows["OP52_REF"]["e_p2"] == 0x6F38B2B4 and rows["OP52_REF"]["conf"] == "V"

    def test_twin_loose_limits(self):
        import menu_map as m
        assert m.twin_loose(0x6F39BBC6, 0x6F3C48EA, 0x29) == ["0x6f39bbe6 cmp 275,d1 / E-P2 0x6f3c490a cmp 289,d1"]
        with pytest.raises(p.Refused):
            m.twin_loose(0x6F39BBC6, 0x6F3C48EA, 0x29, max_diff=0)
        with pytest.raises(p.Refused):
            m.twin_loose(0x6F39BBC6, 0x6F3C48EB, 0x29)

    def test_groups_and_store(self):
        import menu_map as m
        g = {r["name"]: r for r in m.groups()}
        assert g["GROUP_LIST"]["e_p2"] == 0x6F49C4B4 and g["DESC"]["e_p2"] == 0x6F4A5FD4
        assert g["GROUP_D"]["e_p2"] == 0x6F49C3D0
        st = {r["name"]: r for r in m.store_geometry()}
        assert st["TAG_85D4_RECORD"]["e_p2"] == 0x6F2E1F2C and st["INFO_IDS_7040_7047"]["conf"] == "V"
        assert "904" in st["SLOT_GEOMETRY"]["how"] and "452" in st["SLOT_GEOMETRY"]["how"]

    def test_is_imm(self):
        import menu_map as m
        k = 0x6F3C490C - p.BASE2           # cmp 289,d1: its immediate
        assert m._is_imm(k, 289) and not m._is_imm(k, 290)


class TestAspect:
    @classmethod
    def setup_class(cls):
        p.setup_placement()
        import area_aspect as a
        cls.a = a
        cls.ports = {x.i: x for x in a.ports()}

    def test_chains_and_tails(self):
        assert p.T(0x6F56ECBB) == 0x6F59C03B and p.T(0x6F55681E) == 0x6F582A26
        assert p.T(0x6F5ADB58) == 0x6F5E56A4

    def test_every_op_once(self):
        names = {p.ix(i) for i in range(182, 428)}
        assert names <= set(self.ports)

    def test_drops_have_reasons(self):
        dropped = [x for x in self.ports.values() if x.a2 is None]
        assert len(dropped) == 12 and all(x.how for x in dropped)

    def test_icons_in_pocket_b(self):
        icons = [x for x in self.ports.values() if 0x6F344000 <= (x.a2 or 0) < 0x6F345000]
        assert len(icons) == 6
        for x in icons:
            w, h, d, t = struct.unpack_from("<HHIB", x.new, len(x.new) - 12)
            assert (w, h) in ((29, 20), (50, 35)) and d == x.a2 + 0x40000000 and t == 0

    def test_transplant(self):
        out = self.a.transplant(b"\x01\x00\x02\x00", b"\x01\x00\x05\x00", b"\x09\x00\x02\x00")
        assert out == b"\x09\x00\x05\x00"
        with pytest.raises(p.Refused):
            self.a.transplant(b"\x01\x00", b"\x01\x00\x05\x00", b"\x09\x00")

    def test_identical_run(self):
        assert self.a.identical_run(0x6F5AD344, 0x6F5E4F94, 8) >= 24
        assert self.a.identical_run(0x6F5AD344, 0x6F5E4F95, 8) == 0


class TestFnFacts:
    def test_all_facts_hold(self):
        import fn_facts
        assert fn_facts.main() == 0


class TestMains:
    def test_port_main_check(self, capsys):
        assert p.main(["--areas", "area_base,area_is", "--check"]) == 0
        assert "8 ops" in capsys.readouterr().out

    def test_port_main_writes(self, tmp_path):
        out = tmp_path / "x.json"
        assert p.main(["--areas", "area_base,area_is", "--name", "t", "--out", str(out)]) == 0
        import json
        assert json.loads(out.read_text())["sha256"] == BUILDS["area_base,area_is"][1]

    def test_sdk_map_main(self, capsys):
        import sdk_map
        assert sdk_map.main([]) == 0
        assert "| fw_get | 0x6F1C0401 | 0x6F1C1124 | V |" in capsys.readouterr().out

    def test_menu_map_main(self, capsys):
        import menu_map
        assert menu_map.main([]) == 0
        out = capsys.readouterr().out
        assert "| ELEM_CELL | 0x6F3ECA80 | 0x6F416C74 | V |" in out and "| OP52_TABLE |" in out

    def test_reloc_refusals(self):
        with pytest.raises(p.Refused):           # a fix whose E-P1 text does not match
            p.reloc(0x6F1B4800, p.op1(140).new, 0x6F1B4800, {0x6F1B4800: p.Fix("nop", b"\xcb", "nop", "t")})
        with pytest.raises(p.Refused):           # a fix that is never reached
            p.reloc(0x6F1B4800, p.op1(140).new, 0x6F1B4800, {0x6F1B4801: p.Fix("nop", b"\xcb", "nop", "t")})
