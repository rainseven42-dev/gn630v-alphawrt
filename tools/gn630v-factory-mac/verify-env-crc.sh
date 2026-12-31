#!/bin/sh
# Read-only, no raw environment bytes or addresses are printed.
BOOT=$(awk -F: '/"bootloader"/ {print $1; exit}' /proc/mtd)
if [ -z "$BOOT" ] || [ ! -c "/dev/$BOOT" ]; then
    echo 'Bootloader not found'; exit 1
fi
# U-Boot format: little-endian CRC32 over the remaining bytes of the 16 KiB image.
dd if="/dev/$BOOT" bs=16384 skip=31 count=1 2>/dev/null |
    od -An -v -tu1 | awk '
function xor32(a,b, r,bit,i) {
    r=0; bit=1
    for (i=0;i<32;i++) {
        if (a%2 != b%2) r+=bit
        a=int(a/2); b=int(b/2); bit*=2
    }
    return r
}
BEGIN {
    poly=3988292384; crc=4294967295; expected=0; n=0; bad=0
    for (j=0;j<256;j++) {
        v=j
        for (k=0;k<8;k++) {
            if (v%2) v=xor32(int(v/2),poly); else v=int(v/2)
        }
        tbl[j]=v
    }
}
{
    for (i=1;i<=NF;i++) {
        if ($i !~ /^[0-9]+$/ || $i>255) { bad=1; continue }
        b=$i+0
        if (n<4) expected+=b*256^n
        else crc=xor32(int(crc/256),tbl[xor32(crc%256,b)])
        n++
    }
}
END {
    if (bad || n!=16384) { print "U-Boot env CRC32: READ ERROR"; exit 1 }
    if (xor32(crc,4294967295)==expected) print "U-Boot env CRC32: VALID"
    else { print "U-Boot env CRC32: MISMATCH"; exit 1 }
}'
