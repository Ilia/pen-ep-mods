/* The four libc functions GCC may call even in a freestanding build (-ffreestanding): no libc is linked, so a call that
 * is not defined here fails the link instead of crashing the camera. Byte loops, no alignment assumption. The attribute
 * keeps GCC from turning these loops into calls to themselves. */
typedef unsigned int size_t;
#define NOLOOPCALL __attribute__((optimize("no-tree-loop-distribute-patterns")))

NOLOOPCALL void *memcpy(void *d, const void *s, size_t n)
{
	unsigned char *a = d;
	const unsigned char *b = s;

	while (n--)
		*a++ = *b++;
	return d;
}

NOLOOPCALL void *memset(void *d, int c, size_t n)
{
	unsigned char *a = d;

	while (n--)
		*a++ = (unsigned char)c;
	return d;
}

NOLOOPCALL int memcmp(const void *x, const void *y, size_t n)
{
	const unsigned char *a = x, *b = y;

	for (; n; n--, a++, b++)
		if (*a != *b)
			return *a - *b;
	return 0;
}

NOLOOPCALL size_t strlen(const char *s)
{
	size_t n = 0;

	while (s[n])
		n++;
	return n;
}
