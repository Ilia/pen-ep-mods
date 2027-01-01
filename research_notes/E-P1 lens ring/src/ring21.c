/* Cumulative UI counts are diagnostic only. Keep the burst limiter,
 * four checked windows and the original focus throughout one trial. */
#define PROBE_LABEL "P21 GT"
#define REPEAT_WINDOWS 4
#define SESSION_LIMIT 0
#define PASS_LIMIT 1536
#include "live.h"
#include "repeat.h"
