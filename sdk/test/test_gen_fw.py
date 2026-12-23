"""T1-T4: sdk/gen_fw.py (fw_api.toml -> thunks, header, symbols, fakes) and its stock check."""
import struct
import tomllib

import pytest

import gen_fw
from conftest import BASE, E068, REPO, needs_stock

TABLE = tomllib.loads('''
[[func]]
name = "fw_int"
addr = 0x6F191520
regs = ["d2", "d3"]
frame = 12
callers = 2
sig = "00112233445566778899"
args = [{ n = "prm", to = "d0" }]
set = { d1 = 0, a0 = 0 }
ret = "int"
status = "camera"
src = "an int row"

[[func]]
name = "fw_ptr"
addr = 0x6F191620
regs = ["d2"]
frame = 8
callers = 0
sig = "00112233445566778899"
args = [{ n = "a", to = "a0" }, { n = "b", to = "a1" }]
ret = "ptr"
status = "spec"
src = "a pointer row"

[[func]]
name = "fw_leaf"
addr = 0x6F191720
regs = []
frame = 0
callers = 1
sig = "00112233445566778899"
leaf = true
set = { a0 = 0x601E9910 }
ret = "int"
status = "spec"
src = "a leaf row"

[[func]]
name = "fw_later"
addr = 0x6F191820
regs = ["d2", "a2"]
frame = 16
callers = 0
sig = "00112233445566778899"
thunk = false
status = "spec"
src = "listed only"

[[sym]]
name = "SD_BODY"
addr = 0x6F1B300C
src = "x"

[[data]]
name = "SHOWN_KIND"
addr = 0x6025B909
width = 1
src = "plane kind"
''')


def row(name):
    return next(f for f in TABLE["func"] if f["name"] == name)


def with_row(name, **kw):
    return {**row(name), **kw}


# ---- T1: golden text ----------------------------------------------------------------------------------------------

def test_thunk_int_row_moves_nothing_and_loads_constants_in_register_order():
    assert gen_fw.thunk_text(row("fw_int")) == (
        "/* fw_int: an int row */\n"
        '\t.section .text.fw_int,"ax",@progbits\n'
        "\t.global\t_fw_int\n"
        "_fw_int:\n"
        "\tadd\t-4,sp\n"
        "\tclr\td1\n"
        "\tmov\t0,a0\n"
        "\tcall\tFWA_fw_int,[d2,d3],12\n"
        "\tadd\t4,sp\n"
        "\trets\n")


def test_thunk_pointer_row_moves_arguments_and_returns_the_pointer_in_a0():
    t = gen_fw.thunk_text(row("fw_ptr")).split("\n")
    body = t[t.index("_fw_ptr:") + 1:]
    assert body[:7] == ["\tadd\t-4,sp", "\tmov\td0,a0", "\tmov\td1,a1", "\tcall\tFWA_fw_ptr,[d2],8", "\tadd\t4,sp",
                        "\tmov\td0,a0", "\trets"]


def test_thunk_leaf_row_has_an_empty_register_list_and_a_nonzero_constant():
    t = gen_fw.thunk_text(row("fw_leaf"))
    assert "\tmov\t0x601e9910,a0\n\tcall\tFWA_fw_leaf,[],0\n" in t


def test_constants_are_loaded_after_the_argument_moves():
    f = with_row("fw_int", args=[{"n": "x", "to": "a1"}], set={"d1": 0})
    body = gen_fw.thunk_text(f)
    assert body.index("mov\td0,a1") < body.index("clr\td1")


def test_const_line_forms():
    assert gen_fw.const_line("d1", 0) == "clr\td1"
    assert gen_fw.const_line("a0", 0) == "mov\t0,a0"
    assert gen_fw.const_line("a1", 255) == "mov\t0xff,a1"


def test_prototypes_by_return_kind_and_arguments():
    assert gen_fw.proto(row("fw_int")) == "unsigned fw_int(unsigned prm);"
    assert gen_fw.proto(row("fw_ptr")) == "volatile unsigned char * fw_ptr(unsigned a, unsigned b);"
    assert gen_fw.proto(with_row("fw_int", ret="void", args=[])) == "void fw_int(void);"
    assert gen_fw.proto(with_row("fw_int", args=[], ret=None) | {"ret": "void"}) == "void fw_int(void);"


def test_header_has_thunk_prototypes_data_cells_and_row_enum_but_not_unthunked_rows():
    h = gen_fw.render_header(TABLE)
    assert "unsigned fw_int(unsigned prm);" in h and "fw_later" not in h
    assert "#define SHOWN_KIND 0x6025b909u   /* 1 B: plane kind */" in h
    assert "enum { FK_fw_int, FK_fw_ptr, FK_fw_leaf, FW_ROWS };" in h


def test_syms_define_every_thunk_target_and_every_sym_row():
    s = gen_fw.render_syms(TABLE)
    assert "FWA_fw_int = 0x6f191520;" in s and "FWA_fw_leaf = 0x6f191720;" in s and "SD_BODY = 0x6f1b300c;" in s
    assert "fw_later" not in s


def test_table_expectations():
    assert gen_fw.expectations(row("fw_int")) == ["A", "0", "0", "-"] or gen_fw.expectations(row("fw_int")) == ["A", "0", "0", "-"]
    assert gen_fw.expectations(row("fw_ptr")) == ["-", "-", "A", "B"]
    assert gen_fw.expectations(row("fw_leaf")) == ["-", "-", str(0x601E9910), "-"]
    tab = gen_fw.render_tab(TABLE)
    assert '{"fw_int", (void *)fw_int, {FWT_A, 0x0u, 0x0u, FWT_ANY}, 0, 0},' in tab
    assert '{"fw_ptr", (void *)fw_ptr, {FWT_ANY, FWT_ANY, FWT_A, FWT_B}, 1, 0},' in tab
    assert '{"fw_leaf", (void *)fw_leaf, {FWT_ANY, FWT_ANY, 0x601e9910u, FWT_ANY}, 0, 1},' in tab


def test_fake_asm_logs_clobbers_looks_up_by_first_argument_and_leaves_the_stock_way():
    f = gen_fw.fake_asm(1, row("fw_ptr"))
    assert f.startswith("\t.global\tFWA_fw_ptr\nFWA_fw_ptr:\n")
    assert "mov\td0,(FK_LOG+32+4)" in f and "mov\ta1,d1\n\tmov\td1,(FK_LOG+32+16)" in f
    assert "mov\tJUNK,d2\n" in f and "mov\tJUNK,d3" not in f                    # only what its caller saved
    assert "mov\tFK_TAB+128,a0" in f and "mov\t16,a1" in f and "mov\t(FK_RET+4),d0" in f
    assert f.endswith("\tret\t[d2],8\n")


def test_fake_asm_of_a_leaf_without_arguments_has_no_lookup_and_ends_with_retf():
    f = gen_fw.fake_asm(2, row("fw_leaf"))
    assert "FK_TAB" not in f and "mov\t(FK_RET+8),d0\n\tretf\t[],0\n" in f and "JUNK" not in f


def test_host_fakes_log_the_stock_registers_and_return_the_script():
    h = gen_fw.render_fake_host(TABLE)
    assert "unsigned fk_log[24], fk_ret[3], fk_tab[96];" in h
    assert "unsigned fw_int(unsigned prm)\n{\n\tfk_log[0]++;\n\tfk_log[1] = prm;\n\tfk_log[2] = 0x0u;\n\tfk_log[3] = 0x0u;\n\tfk_log[4] = 0;\n\treturn scripted(0, prm);" in h
    assert "fk_log[11] = a;" in h and "fk_log[12] = b;" in h
    assert "return (volatile unsigned char *)(unsigned long)scripted(1, a);" in h
    assert "fk_log[19] = 0x601e9910u;" in h and "return fk_ret[2];" in h


def test_host_fake_of_a_void_row_still_reads_its_script():
    h = gen_fw.render_fake_host({"func": [with_row("fw_int", ret="void")]})
    assert "(void)scripted(0, prm);" in h
    h = gen_fw.render_fake_host({"func": [with_row("fw_int", ret="void", args=[])]})
    assert "\t;\n}" in h


def test_outputs_names():
    assert sorted(gen_fw.outputs(TABLE)) == ["fake_gen.S", "fake_host.c", "fw_gen.h", "fw_syms.ld", "fw_tab.h", "fw_thunks.S"]


def test_table_hash_changes_with_any_row():
    other = {**TABLE, "func": [*TABLE["func"][:-1], with_row("fw_later", frame=20)]}
    assert gen_fw.table_hash(TABLE) != gen_fw.table_hash(other)
    assert len(gen_fw.table_hash(TABLE)) == 64


# ---- T2: validation -----------------------------------------------------------------------------------------------

def bad(**kw):
    with pytest.raises(gen_fw.TableError):
        gen_fw.check_func(with_row("fw_int", **kw))


def test_valid_rows_pass():
    gen_fw.validate(TABLE, E068)


@pytest.mark.parametrize("kw", [
    {"status": "maybe"}, {"ret": "long"}, {"regs": ["d4"]}, {"regs": ["d2", "d2"]}, {"frame": 10}, {"frame": 4},
    {"sig": "0011"}, {"args": [{"n": "a", "to": "d0"}] * 3},
    {"args": [{"n": "a", "to": "d1"}, {"n": "b", "to": "a0"}]},            # arg 0 -> d1 overwrites arg 1 before it is read
    {"args": [{"n": "a", "to": "a2"}]}, {"set": {"d0": 1}}, {"leaf": True},
])
def test_bad_rows_are_refused(kw):
    bad(**kw)


def test_the_error_names_the_row_and_the_problem():
    with pytest.raises(gen_fw.TableError, match=r"fw_int: status 'maybe'"):
        gen_fw.check_func(with_row("fw_int", status="maybe"))
    with pytest.raises(gen_fw.TableError, match=r"fw_int: missing frame"):
        gen_fw.check_func({k: v for k, v in row("fw_int").items() if k != "frame"})


def test_rows_with_more_than_two_arguments_are_fine_when_not_thunked():
    gen_fw.check_func(with_row("fw_int", args=[{"n": "a", "to": "d0"}] * 3, thunk=False))


def test_the_argument_that_stays_in_place_is_allowed():
    gen_fw.check_func(with_row("fw_int", args=[{"n": "a", "to": "d0"}, {"n": "b", "to": "d1"}], set={}))


def test_leaf_rows_have_no_registers_and_no_frame():
    gen_fw.check_func(with_row("fw_leaf"))
    with pytest.raises(gen_fw.TableError):
        gen_fw.check_func(with_row("fw_leaf", frame=4))
    with pytest.raises(gen_fw.TableError):
        gen_fw.check_func(with_row("fw_leaf", regs=["d2"], frame=8))


@pytest.mark.parametrize("edit", [
    lambda t: t["func"].append(dict(row("fw_int"), addr=0x6F191920)),                     # duplicate name
    lambda t: t["func"].append(dict(row("fw_int"), name="other")),                        # duplicate address
    lambda t: t["sym"].append({"name": "SD_BODY", "addr": 0x6F1B3100, "src": "x"}),       # duplicate name across kinds
    lambda t: t["data"].append({"name": "D", "addr": 0x6F191520, "width": 1, "src": "x"}),  # same address as a function
    lambda t: t["sym"].append({"name": "FAR", "addr": 0x10000000, "src": "x"}),            # outside block 0 and RAM
])
def test_duplicates_and_stray_addresses_are_refused(edit):
    t = {k: [dict(r) for r in v] for k, v in TABLE.items()}
    edit(t)
    with pytest.raises(gen_fw.TableError):
        gen_fw.validate(t, E068)


def test_ram_addresses_are_accepted():
    t = {**TABLE, "data": [{"name": "D", "addr": 0x601F79A5, "width": 1, "src": "x"}]}
    gen_fw.validate(t, E068)


# ---- T3: the caller scan on a synthetic block -------------------------------------------------------------------------



def block(calls, funcs):
    """A 0x400-byte block: `funcs` {offset: sig bytes}, `calls` [(site offset, form, target offset, mask, frame)]."""
    code = bytearray(b"\x00" * 0x400)
    for off, sig in funcs.items():
        code[off:off + 10] = sig
    for site, form, target, m, frame in calls:
        rel = target - site
        if form == "cd":
            code[site:site + 5] = bytes([0xCD]) + struct.pack("<h", rel) + bytes([m, frame])
        else:
            code[site:site + 7] = bytes([0xDD]) + struct.pack("<i", rel) + bytes([m, frame])
    return bytes(code)


def table_for(callers, regs=("d2", "d3"), frame=12, sig="00112233445566778899"):
    return {"func": [{"name": "f", "addr": BASE + 0x200, "regs": list(regs), "frame": frame, "callers": callers, "sig": sig}]}


SIG = bytes.fromhex("00112233445566778899")


def test_call_sites_decode_both_forms():
    code = block([(0x10, "cd", 0x200, 0xC0, 12), (0x40, "dd", 0x200, 0xC0, 12)], {0x200: SIG})
    assert sorted(gen_fw.call_sites(code, BASE)) == [(BASE + 0x200, 0xC0, 12, BASE + 0x10), (BASE + 0x200, 0xC0, 12, BASE + 0x40)]


def test_call_sites_see_the_last_possible_position_but_not_a_truncated_call():
    n = 0x400
    code = bytearray(n)
    code[n - 7] = 0xDD
    assert len(list(gen_fw.call_sites(bytes(code), BASE))) == 1
    code = bytearray(n)
    code[n - 6] = 0xDD
    assert list(gen_fw.call_sites(bytes(code), BASE)) == []
    code = bytearray(n)
    code[n - 5] = 0xCD
    assert len(list(gen_fw.call_sites(bytes(code), BASE))) == 1


def test_check_stock_passes_when_callers_agree():
    code = block([(0x10, "cd", 0x200, 0xC0, 12), (0x40, "dd", 0x200, 0xC0, 12)], {0x200: SIG})
    assert gen_fw.check_stock(table_for(2), code, BASE) == []


def test_check_stock_reports_a_caller_with_another_frame_or_register_list():
    code = block([(0x10, "cd", 0x200, 0xC0, 12), (0x40, "dd", 0x200, 0xC0, 16)], {0x200: SIG})
    (msg,) = gen_fw.check_stock(table_for(2), code, BASE)
    assert "callers disagree" in msg and "(192, 12)" in msg and "(192, 16)" in msg
    code = block([(0x10, "dd", 0x200, 0xE0, 12)], {0x200: SIG})
    assert any("callers disagree" in m for m in gen_fw.check_stock(table_for(1), code, BASE))


def test_check_stock_reports_the_caller_count_both_ways():
    code = block([(0x10, "cd", 0x200, 0xC0, 12)], {0x200: SIG})
    assert gen_fw.check_stock(table_for(2), code, BASE) == ["f: 1 callers, table says 2"]
    assert gen_fw.check_stock(table_for(0), code, BASE) == ["f: 1 callers, table says 0"]


def test_check_stock_accepts_zero_callers_for_a_v25_style_row():
    code = block([], {0x200: SIG})
    assert gen_fw.check_stock(table_for(0), code, BASE) == []


def test_check_stock_reports_a_wrong_signature():
    code = block([], {0x200: SIG[::-1]})
    assert gen_fw.check_stock(table_for(0), code, BASE) == [f"f: the 10 bytes at {BASE + 0x200:#x} are not sig"]


def test_calls_to_other_addresses_are_not_counted():
    code = block([(0x10, "cd", 0x300, 0xC0, 12)], {0x200: SIG})
    assert gen_fw.check_stock(table_for(0), code, BASE) == []


def test_register_mask():
    assert gen_fw.mask([]) == 0 and gen_fw.mask(["d2", "d3", "a2", "a3"]) == 0xF0 and gen_fw.mask(["a2"]) == 0x20


# ---- T4: the real table against real stock -------------------------------------------------------------------------

@needs_stock
def test_the_real_table_matches_stock_block_0():
    import oe
    from conftest import SDK
    table = E068.table()
    gen_fw.validate(table, E068)
    stock = (REPO / "firmware/OLY_E_068_1402_0000_0000.BIN").read_bytes()
    assert gen_fw.check_stock(table, oe.unpack(stock)[0][0].code, BASE) == []


def test_the_real_table_validates_and_its_first_five_rows_are_stage_zeros_thunks_in_order():
    from conftest import SDK
    table = E068.table()
    gen_fw.validate(table, E068)
    assert [f["name"] for f in table["func"][:5]] == ["fw_plane_clear", "fw_plane_show", "fw_plane_gate", "fw_display_lcd", "fw_get"]
    assert {f["status"] for f in table["func"][:5]} == {"camera"}


def test_main_writes_the_six_files(tmp_path, capsys):
    assert gen_fw.main([str(tmp_path / "o")]) == 0
    assert sorted(p.name for p in (tmp_path / "o").iterdir()) == ["fake_gen.S", "fake_host.c", "fw_gen.h", "fw_syms.ld", "fw_tab.h", "fw_thunks.S"]
    assert "14 thunks, table hash" in capsys.readouterr().out
    assert gen_fw.main([]) == 2 and gen_fw.main(["--check"]) == 2


@needs_stock
def test_main_check_reports_the_row_count(tmp_path, capsys):
    assert gen_fw.main([str(tmp_path / "o"), "--check"]) == 0
    assert "22 rows match stock block 0" in capsys.readouterr().out
