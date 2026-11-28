FROM fedora:43
RUN dnf install -y cronie libfaketime && dnf clean all
