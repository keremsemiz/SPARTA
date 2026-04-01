#!/bin/bash
set -e

# install packages required
echo "---> Installing system packages..."
if [ -f /usr/bin/apt-get ]; then
    apt-get update && apt-get install -y --no-install-recommends sqlite3 libsqlite3-dev
elif [ -f /usr/bin/yum ]; then
    yum install -y sqlite-devel
fi

# execute
/usr/libexec/s2i/assemble