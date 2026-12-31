#!/usr/bin/env python3
"""Synthetic model and CRC diagnostic tests; does NOT execute the kernel C patch."""
import re, zlib, struct, subprocess
from pathlib import Path
O=0x7c000; N=0x4000; SIZE=0x80000

def image(entries):
    payload=b'\0'.join(entries)+b'\0\0'; payload=payload.ljust(N-4,b'\xff')
    return struct.pack('<I',zlib.crc32(payload))+payload

def parse_model(provider, offset, size):
    if offset<0 or offset>=len(provider) or size<4 or size>len(provider)-offset:
        raise ValueError('bounds')
    env=provider[offset:offset+size]; payload=env[4:]
    if struct.unpack('<I',env[:4])[0]!=zlib.crc32(payload): raise ValueError('crc')
    pos=4
    for record in payload.split(b'\0'):
        if not record: break
        name, sep, val=record.partition(b'=')
        if sep and name==b'ethaddr':
            return offset+pos+len(name)+1,val
        pos+=len(record)+1
    raise ValueError('missing ethaddr')

def check_crc_script(env, expected):
    script=(Path(__file__).parent/'verify-env-crc.sh').read_text()
    awk=script.split("| awk '\n",1)[1].rsplit("'",1)[0]
    p=subprocess.run(['awk',awk],input=' '.join(map(str,env)),text=True,capture_output=True)
    assert (p.returncode==0)==expected, p.stdout+p.stderr
    print('PASS read-only CRC AWK:',p.stdout.strip())

for entries, want in [([b'serial=test',b'ethaddr=02:11:22:33:44:55'],b'02:11:22:33:44:55'),([b'other='+b'x'*1200,b'ethaddr=02:11:22:33:44:66'],b'02:11:22:33:44:66')]:
    env=image(entries); provider=b'\xff'*O+env
    offset,value=parse_model(provider,O,N)
    assert value==want and provider[offset:offset+17]==want and offset!=0x7c34e
    print('PASS moved ethaddr lookup and absolute cell offset')
    check_crc_script(env,True)
bad=bytearray(env); bad[-1]^=1
check_crc_script(bad,False)
for p,o,n in [(provider,O,N+1),(provider,SIZE,N),(provider,O,0),(b'\xff'*O+bad,O,N)]:
    try: parse_model(p,o,n)
    except ValueError as e: print('PASS rejected',e)
    else: raise AssertionError('invalid input accepted')
print('All synthetic model tests passed; kernel build and hardware testing remain outstanding.')
