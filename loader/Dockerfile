# The Harmony Programming Tool 1.3 needs Qt 4, which later releases do not have.
FROM ubuntu:18.04
ADD --checksum=sha256:fd47cba9e5e477cf51d02c1d53ac241e7d2ba4a97d2a41c2edca818e3caca9d4 \
    https://github.com/sa666666/harmonycart/releases/download/release-1.3/harmonycart_1.3-1_amd64.deb /harmonycart.deb
RUN apt-get update -qq \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends libqtgui4 xauth xvfb \
    && dpkg -i --force-depends /harmonycart.deb \
    && rm -rf /harmonycart.deb /var/lib/apt/lists/*
# As the first process xvfb-run would wait for ever, so a shell is.
ENTRYPOINT ["sh", "-c", "xvfb-run -a harmonycart \"$@\"; exit $?", "sh"]
CMD ["-bios", "/usr/share/harmonycart/eeloader_ntsc.bin"]
