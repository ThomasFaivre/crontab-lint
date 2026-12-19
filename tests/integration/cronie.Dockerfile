FROM fedora:45
RUN dnf install -y cronie libfaketime && dnf clean all
