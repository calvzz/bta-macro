#!/bin/bash
# Builds dist/bta-macro-<version>.jar without Gradle.
# Needs: JDK 17+, the BTA 8.0.1 client jar, a Fabric loader jar and a sponge-mixin jar (for compiling only):
#   BTA_CLIENT=.../client.jar FABRIC_LOADER=.../fabric-loader.jar MIXIN=.../sponge-mixin.jar LWJGL=.../lwjgl-3.3.3.jar ./build.sh
set -e
cd "$(dirname "$0")"
VERSION=1.0.0
rm -rf build && mkdir -p build/classes dist
javac -proc:none --release 17 -cp "$BTA_CLIENT:$FABRIC_LOADER:$MIXIN:$LWJGL" -d build/classes $(find src/main/java -name '*.java')
cp -r src/main/resources/* build/classes/
(cd build/classes && jar cf ../../dist/bta-macro-$VERSION.jar .)
echo "built dist/bta-macro-$VERSION.jar"
