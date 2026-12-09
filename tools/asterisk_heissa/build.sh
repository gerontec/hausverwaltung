#!/bin/bash
# Build Asterisk 22 from source on heissa (Debian 13), minimal module set for a SIP call-in gateway.
set -euo pipefail
exec > /root/asterisk_build.log 2>&1
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y build-essential pkg-config libedit-dev libjansson-dev libxml2-dev uuid-dev \
  libsqlite3-dev libssl-dev libsrtp2-dev wget bzip2 patch
mkdir -p /usr/src && cd /usr/src
[ -f asterisk-22-current.tar.gz ] || wget -q https://downloads.asterisk.org/pub/telephony/asterisk/asterisk-22-current.tar.gz
rm -rf asterisk-22.*/ ; tar xzf asterisk-22-current.tar.gz
cd asterisk-22.*/
./configure --with-jansson-bundled=no --with-pjproject-bundled >/dev/null
make menuselect.makeopts
# no legacy/unused heavy modules
menuselect/menuselect --disable-category MENUSELECT_ADDONS --disable chan_iax2 --disable chan_dahdi \
  --enable CORE-SOUNDS-EN-GSM --enable CORE-SOUNDS-DE-GSM --enable EXTRA-SOUNDS-EN-GSM menuselect.makeopts || true
make -j2
make install
make config || true
ldconfig
echo BUILD_DONE
