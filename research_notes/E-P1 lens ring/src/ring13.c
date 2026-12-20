/* E068 resets the accumulator at 6F1DE4F6 before sending the data.
 * The five-byte masked transfers have separate payload-only sums. */
#define SET_SUM 0x12
#define CLEAR_SUM 0x02
#define PROBE_LABEL "P13 GT"
#include "rotation.h"
