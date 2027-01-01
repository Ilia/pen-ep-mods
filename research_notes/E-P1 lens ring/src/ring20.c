/* The camera reached 958 reads in the former 1024-pass budget.
 * Allow both the active reads and post-clear confirmation to finish. */
#define PROBE_LABEL "P20 GT"
#define REPEAT_WINDOWS 4
#define SESSION_LIMIT 48
#define PASS_LIMIT 1536
#include "live.h"
#include "repeat.h"
