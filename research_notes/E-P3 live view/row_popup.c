/* The MF Assist view has room for more than two rows. Use the same
   model and native repaint, but only for the six private settings. */
typedef unsigned char byte;
typedef unsigned short half;
typedef unsigned word;
#define H(a) (*(volatile half *)(a))
#define W(a) (*(volatile word *)(a))
#define PICK 1747

extern unsigned value(unsigned id);

static unsigned selected(void)
{
    unsigned index = H(0x603536a2);
    if (index >= 79) return 0;
    word item = 0x6ea75100 + 16 * index;
    if (H(item) != H(0x603536a0)) return 0;
    unsigned id = W(item + 4);
    return id >= 7040 && id <= 7045 ? id : 0;
}

static unsigned list(unsigned id)
{
    if (id < 7043) return 0x6f1e7050; /* Stock Off/On. */
    return W(0x6f1e8c28 + 4 * (id - 7043));
}

static unsigned count(unsigned id)
{
    return id < 7043 ? 2 : id == 7044 ? 3 : 4;
}

/* Sensitivity is displayed Low, Normal, High but stored as 1, 0, 2. */
static unsigned position(unsigned id, unsigned pick, int delta)
{
    unsigned n = count(id);
    if (!delta || pick >= n) {
        unsigned saved = value(id), rows = list(id);
        for (unsigned i = 0; i < n; i++)
            if (W(rows + 24 * i) == saved) return i;
        return 0;
    }
    if (delta < 0) return pick ? pick - 1 : n - 1;
    return pick + 1 < n ? pick + 1 : 0;
}

unsigned redraw(byte *obj, int delta)
{
    unsigned id = selected();
    if (!id) return 0;
    byte *model = obj + 168;
    unsigned n = count(id), rows = list(id);
    unsigned pick = position(id, obj[PICK], delta);
    obj[PICK] = pick;
    H(model) = 528 + H(0x603536a0);
    H(model + 6) = n;
    H(model + 10) = n;
    for (unsigned i = 0; i < n; i++) {
        byte *r = model + 14 + i * 40;
        r[0] = i == pick ? 2 : 1;
        r[1] = 0;
        r[7] = 2;
        H(r + 8) = H(rows + 24 * i + 8);
    }
    return 1;
}

/* Zero resumes the original save. Never index a list with a stale
   selection or send an invalid value to the GUI setter. */
unsigned selection(byte *obj)
{
    unsigned id = selected(), pick = obj[PICK];
    if (!id) return 0;
    if (pick >= count(id)) return ~0u;
    return (id << 16) | W(list(id) + 24 * pick);
}
