/* Renew clean windows continuously. Require a physical half-press in
 * restored live view before applying the release dwell after LV loss. */
#define PROBE_LABEL "P24 GT"
#define TRACE_GATES
#define MANUAL_RESTART
#define AFTER_RELEASE
#define WAKE_HALF
#define REPEAT_WINDOWS 0
#define SESSION_LIMIT 0
#define PASS_LIMIT 1536
#include "live.h"
#include "repeat.h"
