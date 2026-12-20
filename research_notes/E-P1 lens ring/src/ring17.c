/* One P -> A session. Recheck both pages for every window. */
#define PROBE_LABEL "P17 GT"
#define SHOOTING_RETURN 0x6F3BA231
#define SHOOTING_TABLE 0x6F4B1988
#define REPEAT_WINDOWS 8
extern unsigned av_table(void);
#include "receive.h"
#include "repeat.h"
