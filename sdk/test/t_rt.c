/* rt/rt.c: the four libc functions, sim and host. The host build renames them (-Dmemcpy=rt_memcpy ...). */
#include "t_common.h"

#ifdef HOST
#define memcpy rt_memcpy
#define memset rt_memset
#define memcmp rt_memcmp
#define strlen rt_strlen
#endif
typedef unsigned int size_t;
void *memcpy(void *, const void *, size_t);
void *memset(void *, int, size_t);
int memcmp(const void *, const void *, size_t);
size_t strlen(const char *);

int main(void)
{
	unsigned char a[8] = {1, 2, 3, 4, 5, 6, 7, 8}, b[8] = {9, 9, 9, 9, 9, 9, 9, 9}, c[8];
	unsigned i, ok = 1;

	check(memcpy(b + 1, a, 3) == b + 1 && b[0] == 9 && b[1] == 1 && b[2] == 2 && b[3] == 3 && b[4] == 9, 1);
	check(memcpy(c, a, 0) == c, 2);                                     /* n = 0 copies nothing */
	check(memset(c, 0x1FF, 5) == c, 3);                                 /* the value is an int, only its low byte counts */
	for (i = 0; i < 5; i++)
		ok &= c[i] == 0xFF;
	check(ok, 4);
	memset(a, 0, 0);
	check(a[0] == 1, 5);
	check(memcmp(a, a, 8) == 0 && memcmp(a, b, 0) == 0, 6);
	b[2] = 3;                                                           /* a = 1 2 3 .., b = 9 1 3 .. */
	check(memcmp(a, b, 8) < 0 && memcmp(b, a, 8) > 0, 7);
	check(memcmp(a, b, 0) == 0, 8);
	a[3] = 200;
	b[3] = 100;
	b[0] = a[0];
	b[1] = a[1];
	b[2] = a[2];
	check(memcmp(a, b, 4) == 100 && memcmp(b, a, 4) == -100, 9);        /* unsigned byte compare, the difference */
	check(strlen("") == 0 && strlen("abc") == 3, 10);
	return fails;
}
