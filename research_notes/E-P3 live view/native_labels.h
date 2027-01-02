/* MOV prepares two small, full-size tiles per private img3 buffer.
   DISPLAY copies only the tiles paired with its selected buffer, after
   the GUI flip and palette upload. Never call the GUI from DISPLAY. */
#define OSD __attribute__((section(".osd"), noinline))
#define OSD_PITCH 896
#define CLEAR 0xffffffffu
#define PERCENT_SIZE (72 * 28)
#define NAME_SIZE (172 * 54)
#define WRAPPED 0x400u
extern volatile byte percent_visible;

struct glyph { unsigned short offset, width; };
static const struct glyph *const font = (const struct glyph *)0x6ea6cd80;
static const char symbols[] = "0123456789%ABCDEFGHIJKLMNOPQRSTUVWXYZ&?'+-./:(),!_";

struct tiles {
    word percent[PERCENT_SIZE / 4], film[NAME_SIZE / 4];
};
struct publication {
    word key[2];
    byte dirty[2], coloured;
};
#define STATE (*(volatile struct publication *)0x6ea75030)
#define TILES(i) (((struct tiles *)0x6eab4800) + (i))

static OSD byte *stamp(byte *out, unsigned pitch, unsigned index)
{
    if (!symbols[index]) return out + 6;
    word base = index < 11 ? 0x6ea74700 : 0x6ea7c800;
    const word *column = (const word *)(base + font[index].offset);
    for (unsigned x = 0; x < font[index].width; x++, out++) {
        byte *pixel = out;
        for (unsigned block = 0; block < 3; block++) {
            word packed = *column++;
            for (unsigned n = block == 2 ? 8 : 10; n; n--) {
                *pixel = 0xf8 | (packed & 7);
                packed >>= 3;
                pixel += pitch;
            }
        }
    }
    return out;
}

static OSD word film_tile(byte *out, const byte *name)
{
    byte indices[15];
    unsigned length = 0, width = 0;
    while (length < 15 && name[length]) {
        unsigned c = name[length], i = 0;
        if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
        while (symbols[i] && symbols[i] != c) i++;
        indices[length++] = i;
        width += symbols[i] ? font[i].width : 6;
    }
    /* The first row of each glyph is clear. Start wrapped names one
       row early and share that clear row with the preceding baseline. */
    byte *pen = out + (width > 172 ? 0 : 13 * 172);
    for (unsigned i = 0; i < length; i++) {
        if (width > 172 && i == 8) pen = out + 26 * 172;
        pen = stamp(pen, 172, indices[i]);
    }
    return width > 172 ? WRAPPED : 0;
}

static OSD void prepare_labels(word plane, word key, const byte *name)
{
    unsigned i = plane == BACK;
    key = (key & 0xff0001ff) | 0x200;
    if ((STATE.key[i] & ~WRAPPED) == key) return;
    struct tiles *tiles = TILES(i);
    for (unsigned n = 0; n < PERCENT_SIZE / 4; n++) tiles->percent[n] = CLEAR;
    for (unsigned n = 0; n < NAME_SIZE / 4; n++) tiles->film[n] = CLEAR;
    unsigned percent = key >> 24;
    if (percent) {
        byte *pen = (byte *)tiles->percent;
        if (percent == 100) pen = stamp(pen, 72, 1);
        if (percent >= 10) pen = stamp(pen, 72, percent / 10 % 10);
        pen = stamp(pen, 72, percent % 10);
        stamp(pen, 72, 10);
    }
    if (name) key |= film_tile((byte *)tiles->film, name);
    STATE.key[i] = key;
}

static OSD int covered(word reg, word first, word clear, unsigned x, unsigned y, unsigned w, unsigned h)
{
    word address = lcd_address(reg);
    if (address != first && address != first + 448 * 600) return 1;
    const volatile word *row = (const volatile word *)(address + 448 * y + x / 2);
    for (; h; h--, row += 112)
        for (unsigned j = 0; j < w / 8; j++)
            if (row[j] != clear) return 1;
    return 0;
}

static OSD int blocked(word layers, unsigned x, unsigned y, unsigned w, unsigned h)
{
    return ((layers & 2) && covered(0x9a900048, 0xae4dae00, CLEAR, x, y, w, h)) ||
           ((layers & 4) && covered(0x9a900044, 0xae55e200, 0x77777777, x, y, w, h));
}

/* 248..253 are private only while the six normally transparent palette
   entries are ours. Never erase a new stock pixel over an old letter. */
static OSD int free_area(const volatile word *row, unsigned width, unsigned height)
{
    for (; height; height--, row += OSD_PITCH / 4)
        for (unsigned x = 0; x < width; x++) {
            word pixels = row[x];
            if ((pixels & 0xf8f8f8f8) != 0xf8f8f8f8) return 0;
            word diff = pixels ^ 0xfefefefe;
            if ((diff - 0x01010101) & ~diff & 0x80808080) return 0;
        }
    return 1;
}

static OSD int paint(volatile word *row, const word *tile, unsigned width, unsigned height)
{
    if (tile && !free_area(row, width, height)) tile = 0;
    for (; height; height--, row += OSD_PITCH / 4) {
        for (unsigned x = 0; x < width; x++) {
            word old = row[x];
            if (tile) {
                word next = *tile++;
                if (old != next) row[x] = next;
            } else if (old != CLEAR) {
                volatile byte *p = (volatile byte *)(row + x);
                for (unsigned j = 0; j < 4; j++)
                    if ((unsigned)(p[j] - 248) < 6) p[j] = 255;
            }
        }
    }
    return tile != 0;
}

/* DISPLAY uploads 256 words from record + 1124 at 0x6e89066f.
   Treat the LCD palette as write-only, even on a flip with no upload.
   Never change the stock copy or borrow entries in use by the GUI. */
static OSD int colours(const volatile word *palette, int enable)
{
    volatile word *tail = (volatile word *)0x9a9007e0;
    for (unsigned i = 0; i < 6; i++)
        if (palette[248 + i] != 0x808001) return 0;
    for (unsigned i = 0; i < 6; i++)
        tail[i] = enable ? palette[i < 3 ? i + 4 : i + 13] : 0x808001;
    STATE.coloured = enable;
    return 1;
}

/* A single-line name must not blink when a stock widget repaints in
   the unused margins. Withdraw the previous two-line tile once per
   LCD buffer before shrinking the area we check and write. */
static OSD void paint_name(word layers, word address, const word *tile, int wrapped, int was_wrapped)
{
    volatile word *row = (volatile word *)(address + 364 * OSD_PITCH + 12);
    if (!wrapped && was_wrapped) paint(row, 0, 43, 54);
    unsigned inset = wrapped ? 0 : 13;
    unsigned height = wrapped ? 54 : 28;
    if (tile && blocked(layers, 8, 364 + inset, 176, height)) tile = 0;
    paint(row + inset * (OSD_PITCH / 4), tile ? tile + inset * 43 : 0, 43, height);
}

OSD void publish_labels(const volatile byte *record)
{
    const volatile word *palette = (const volatile word *)(record + 1124);
    word layers = W(0x9a900030), address = lcd_address(0x9a90004c);
    word plane = lcd_address(0x9a900040);
    unsigned i = plane == BACK, buffer = address == 0xae457a00;
    percent_visible = 0;
    if (!(layers & 1) || (!buffer && address != 0xae3d4600)) {
        if (STATE.coloured) colours(palette, 0);
        return;
    }
    /* The shooting icons time out without changing the INFO layout.
       Use the stock idle flag (getter 0x6efc1e14) at the display flip,
       including when MOV still holds the previous frame. */
    word key = !W(0x6067ca54) && (layers & 8) && (i || plane == FRONT) ? STATE.key[i] : 0;
    unsigned want = key && (key & 255) < 10 ? 2 : 0;
    if (key >> 24) want |= 1;
    unsigned dirty = STATE.dirty[buffer];
    unsigned update = want | dirty;
    if (!update && !STATE.coloured) return;
    if (!colours(palette, want != 0)) return;
    struct tiles *tiles = TILES(i);
    if (update & 1) {
        int show = (want & 1) && !blocked(layers, 24, 55, 72, 28);
        percent_visible = paint((volatile word *)(address + 55 * OSD_PITCH + 24),
                                show ? tiles->percent : 0, 18, 28);
    }
    if (update & 2) {
        if (key & WRAPPED) want |= 4;
        paint_name(layers, address, (want & 2) ? tiles->film : 0, want & 4, dirty & 4);
    }
    STATE.dirty[buffer] = want;
}
