/* Host checks for section limits and whole-record replacement. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "recipe.c"

byte sd_recipes[12][576], enabled[121], scratch[1024];
word labels[12][22];
volatile byte loaded;
static byte file[1024];
static unsigned calls;

unsigned read_lut(const char *path, byte *out) {
    char expected[24];
    snprintf(expected,sizeof expected,"C:\\LOOKS\\ART%u.LUT",++calls);
    assert(!strcmp(path,expected));
    memcpy(out,file,sizeof file);
    if (calls == 2) return 0;
    if (calls == 3) out[6] = 0;
    return sizeof file;
}

static void put(int at, int v) {
    file[at] = v;
    file[at+1] = v >> 8;
}

static void limits(void) {
    memcpy(file,"LUT1",4);
    assert(valid(file,528) && valid(file,1024));
    assert(!valid(file,527) && !valid(file,1025));
    for (int i=0; i<4; i++) {
        file[i] ^= 1;
        assert(!valid(file,528));
        file[i] ^= 1;
    }
    for (int i=0; i<256; i++) put(16+2*i,4*i);
    put(526,1023);
    assert(valid(file,528));
    put(526,1024);
    assert(!valid(file,528));
    put(526,1015);
    assert(!valid(file,528));
    put(526,1023);
    put(570,256); put(572,256);
    memcpy(file+706," ~123456789ABCD",16);
    const int end[] = {552,570,574,702,705,722};
    for (int i=0; i<6; i++) {
        file[6] = 1<<i;
        assert(valid(file,end[i]));
        assert(!valid(file,end[i]-1));
    }
    file[6] = 63;
    const int low[] = {-128,-1024,64,0,-4,-5,-2};
    const int high[] = {127,1023,1023,1024,4,4,1};
    for (int i=0; i<7; i++) {
        int at = i<4 ? end[i]-2 : 702+i-4;
        for (int j=0; j<4; j++) {
            int v = j<2 ? low[i]-j : high[i]+j-2;
            if (i<4) put(at,v); else file[at] = v;
            assert(valid(file,722)==(j%2==0));
        }
        if (i<4) put(at,low[i]); else file[at] = 128;
        assert(valid(file,722));
    }
    for (int c=0; c<=255; c++) {
        file[706] = c;
        assert(valid(file,722)==(c>=32 && c<=126));
    }
    file[706] = 'X'; file[721] = 'X';
    assert(!valid(file,722));
    file[721] = 0;
}

int main(void) {
    limits();
    memset(sd_recipes,0xab,sizeof sd_recipes);
    memset(labels,0xab,sizeof labels);
    memset(enabled,0xab,sizeof enabled);
    for (int i=0; i<6; i++) put(528+2*i,-128);
    stage();
    assert(loaded==1 && calls==12 && enabled[101]==0);
    for (int i=110; i<=118; i++) assert(enabled[i]==0xab);
    assert(!labels[1][6] && !labels[2][6]);
    for (int i=0; i<12; i++) {
        byte *r=sd_recipes[i];
        if (i==1) { assert(r[0]==0xab); continue; }
        assert(enabled[i<10?100+i:109+i]==1);
        assert(!memcmp(r,file+16,512));
        for (int j=562; j<576; j++) assert(!r[j]);
        if (i==2) {
            for (int j=512; j<536; j++) assert(!r[j]);
            for (int j=536; j<544; j+=2) assert(get(r+j)==256);
            for (int j=0; j<9; j++) assert(get(r+544+2*j)==(j%4?0:256));
        } else {
            assert(!memcmp(r+512,file+528,24));
            assert(!get(r+536) && !get(r+538));
            assert(!memcmp(r+540,file+570,4));
            assert(!memcmp(r+544,file+552,18));
            for (int j=0; j<16; j++) assert(labels[i][6+j]==file[706+j]);
        }
    }
    put(538,-127);
    decode(sd_recipes[0],file);
    assert(get(sd_recipes[0]+536)==256 && get(sd_recipes[0]+538)==256);
    return 0;
}
