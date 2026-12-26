/* Stock E-P1 1.4 (OLY_E_068_1402) functions and data, by address. Every line is a claim: see the README table. */
#ifndef FW_H
#define FW_H

#define RB(a) (*(volatile unsigned char *)(a))
#define RW(a) (*(volatile unsigned int *)(a))

/* thunks in fw.S */
void fw_plane_clear(unsigned id, unsigned colour);   /* clear the plane buffer (stock draw, 0 boxes) */
void fw_plane_show(unsigned kind, unsigned id);
unsigned fw_plane_gate(void);
unsigned fw_display_lcd(void);
unsigned fw_get(unsigned prm);                        /* settings getter, index 0 */
unsigned fw_info(unsigned id);                        /* raw info getter 0x6F34CA1E */

/* face-detection plane: 320x240, one byte per pixel, palette index 0 = transparent, 1 = white (V, overlay.md) */
#define PLANE_W 320
#define PLANE_H 240
#define PLANE_ID 0x1F01u
#define PLANE ((volatile unsigned char *)0xAEE20000)

/* data (V, overlay.md and the stage-2/4 stubs) */
#define SHOWN_KIND   0x6025B909u   /* last plane kind: 2 = a plane is shown */
#define FACE_OWNER   0x60266769u   /* 0 = the face task holds the plane */
#define MOV_TIMEOUT  0x6025D328u   /* 60 = live view through-run, -1 = not running */
#define TAKEFCS_MF   0x601F79A5u   /* 1 = manual focus */
#define TAKEFCS_LV   0x601F79ADu   /* 1 = live view (focus side) */
#define PRM_PEAKING  0x9A21u       /* the PEAKING menu row: 0 off, 1..3 colour (peaking stub, V) */

#endif
