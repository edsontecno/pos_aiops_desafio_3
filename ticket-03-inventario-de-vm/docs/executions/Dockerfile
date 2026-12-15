FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      openssh-server \
      iproute2 \
      util-linux \
      procps \
      ca-certificates && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /run/sshd && \
    useradd -m -s /bin/bash auditor && \
    mkdir -p /home/auditor/.ssh && \
    chmod 700 /home/auditor/.ssh

COPY id_ed25519.pub /home/auditor/.ssh/authorized_keys

RUN chown -R auditor:auditor /home/auditor/.ssh && \
    chmod 600 /home/auditor/.ssh/authorized_keys && \
    sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config && \
    sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config

EXPOSE 22

CMD ["/usr/sbin/sshd", "-D", "-e"]
