"""Host regression tests for pure firmware routines. No camera or SD access."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def section(file, start, end):
    text = (ROOT / "plugins" / file).read_text()
    i = text.index(start)
    return text[i:text.index(end, i)]


def run():
    # Use actual C implementations without pulling in ARM-specific asm.
    code = r"""
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include <limits.h>
typedef struct { char name[64]; } S5DirEntry;
typedef struct {
    int (*fs_dir_list)(const char *, int (*)(const void *, void *), void *);
    int (*fs_write_file)(const char *, const uint8_t *, uint32_t);
} S5CoreApi;
#define MON_GYRO_RING_CAP 128u
static uint32_t g_gyro_seq, g_gyro_ring_pos, g_gyro_orient;
static int16_t g_trk_tpl_y[64], g_trk_tpl_g[64];
"""
    code += section("p_mon.c", "typedef struct {\n    uint32_t ts_us;", "static const S5CoreApi")
    code += "static MonImuSample g_gyro_ring[MON_GYRO_RING_CAP];\n"
    code += section("p_mon.c", "static uint32_t mon_append_str", "static void mon_imu_poll")
    code += section("p_mon.c", "static int mon_log_entry", "/* ---- 3. WFM")
    code += section("p_photo.c", "static inline uint32_t lvcnd_unpack9", "static void lvcnd_leaf_hook")
    code += section("p_sys.c", "static int cleansd_component_ok", "static int cleansd_collect")
    code += section("p_af.c", "static inline int32_t af_clamp_i32", "\n}") + "\n}\n"
    code += section("p_af.c", "static inline __attribute__((always_inline)) uint32_t af_sample_core", "/* Consume pending")
    code += section("p_color.c", "/* 81-wavelength spectral", "/* Pure fixed-point trilinear")
    code += r"""
static int write_ok;
static int list(const char *dir, int (*cb)(const void *,void *), void *ctx) {
    assert(!strcmp(dir, "A:\\S5_MODS"));
    S5DirEntry old = {"gyro_0000.gcsv"};
    cb(&old,ctx);
    return 1;
}
static int record(const char *path, const uint8_t *src, uint32_t len) {
    assert(!strcmp(path, "A:\\S5_MODS\\GYRO_0001.GCSV"));
    int rows = 0;
    for (unsigned i=0; i<len; i++) if (src[i]=='\n') ++rows;
    assert(rows == 128 + 8 && src[len-1]=='\n');
    return write_ok;
}
int main(void) {
    S5CoreApi api = {list,record};
    for (unsigned i=0; i<128; i++)
        g_gyro_ring[i]=(MonImuSample){UINT32_MAX-i,-32768,-32768,-32768,-32768,-32768,-32768};
    g_gyro_ring_pos=257;
    mon_gyro_flush_gcsv(&api);
    assert(g_gyro_ring_pos==257 && g_gyro_seq==0);
    write_ok=1;
    mon_gyro_flush_gcsv(&api);
    assert(!g_gyro_ring_pos && g_gyro_seq==2);
    assert(cleansd_component_ok("P1000001.RW2",13));
    assert(!cleansd_component_ok("P1000001.RW2",12));
    const char *bad[]={"", ".", "..", "foo/bar", "foo\\bar", "a*", "a?", "a:", "a.", "a "};
    for (unsigned i=0; i<sizeof(bad)/sizeof(*bad); ++i) assert(!cleansd_component_ok(bad[i],16));
    FilmBand bands[74];
    for (int f=0; f<8; f++) {
        spktr_prepare(bands, &k_film_stocks[f]);
        int wr=0,wg=0,wb=0;
        for(int i=0;i<74;i++){
            FilmBand v=bands[i];
            wr+=v.r; wg+=v.g; wb+=v.b;
            unsigned d=v.r+v.g+v.b;
            assert(d && d<=24);
            for(unsigned n=0;n<=255*d;n++) assert((n*v.reciprocal>>20)==n/d);
        }
        assert(wr==484 && wg==400 && wb==323);
    }
    uint8_t im[128*96];
    uint32_t seed=1;
    for(unsigned i=0;i<sizeof(im);i++) im[i]=(seed=seed*1664525u+1013904223u)>>24;
    for (unsigned k=0; k<16384; ++k) {
        uint32_t pix[9],packed[4],out[4],other[4];
        for(unsigned i=0;i<9;i++) pix[i]=(k+101*i)&16383;
        lvcnd_pack9(packed,pix,(k&3u)<<30);
        assert((packed[3]>>30)==(k&3));
        for(unsigned i=0;i<9;i++) assert(lvcnd_unpack9(packed,i)==pix[i]);
        for(unsigned i=0;i<4;i++) other[i]=~packed[i];
        lvcnd_blend(other,packed,out,1,0,seed);
        assert(!memcmp(out,packed,sizeof(out)));
        lvcnd_blend(other,out,out,1,32768,seed);
        assert((out[3]>>30)==(k&3));
        for(unsigned i=0;i<9;i++){
            unsigned v=lvcnd_unpack9(out,i);
            assert(v==8191 || v==8192);
        }
    }
    af_sample_tpl_8x8(im,128,128,96,60,40,43,51,g_trk_tpl_y,g_trk_tpl_g);
    for(int y=0;y<96;y++) for(int x=0;x<128;x++) {
        unsigned full=af_score_cand_8x8(im,128,128,96,x,y,43,51,UINT32_MAX);
        for(unsigned lim=0;lim<20000;lim+=997){
            unsigned got=af_score_cand_8x8(im,128,128,96,x,y,43,51,lim);
            assert(got==(full<lim?full:lim));
        }
    }
    puts("PASS gyro, CleanSD, 16384 Live ND groups, 8 film profiles, 258048 AF pruning comparisons");
}
"""
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "processing"
        subprocess.run(["clang", "-O2", "-fsanitize=address,undefined",
                        "-fno-sanitize-recover=all", "-x", "c", "-", "-o", exe],
                       input=code, text=True, check=True)
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    run()
