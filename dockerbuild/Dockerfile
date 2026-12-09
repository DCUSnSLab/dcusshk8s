# path : dcusshk8s/dockerbuild
# docker build -f Dockerfile -t harbor.cu.ac.kr/k8s_dynamic_allocator/user_pod:{tag} .
# docker push harbor.cu.ac.kr/k8s_dynamic_allocator/user_pod:{tag}

FROM ubuntu:20.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y sudo gcc vim python3 git gdb make htop openssh-server curl pip

# SSH 설정: PAM 비활성화, 공개키 인증 허용, Root 로그인 허용
RUN mkdir -p /run/sshd && \
    sed -i 's/UsePAM yes/UsePAM no/g' /etc/ssh/sshd_config && \
    sed -i '/Subsystem/d' /etc/ssh/sshd_config && \
    echo "Subsystem sftp /usr/lib/openssh/sftp-server" >> /etc/ssh/sshd_config && \
    echo "PubkeyAuthentication yes" >> /etc/ssh/sshd_config && \
    echo "PermitRootLogin yes" >> /etc/ssh/sshd_config

RUN useradd -s /bin/bash -u 1000 dcuuser && \
    mkdir -p /home/dcuuser && \
    chown -R dcuuser:dcuuser /home/dcuuser && \
    echo "dcuuser:dcuuser" | chpasswd && \
    adduser dcuuser sudo
RUN echo 'dcuuser ALL=(ALL) NOPASSWD:ALL' | tee -a /etc/sudoers

USER dcuuser

WORKDIR /home/dcuuser
RUN git config --global user.name "dcuuser" # buildkit
RUN git config --global user.email dcuuser@test.com # buildkit
RUN echo 'set nu' > /home/dcuuser/.vimrc # buildkit

# run script install (switch to root)
USER root
RUN apt-get update && apt-get install -y jq dos2unix netcat-openbsd python3-requests && rm -rf /var/lib/apt/lists/*
COPY run /usr/local/bin/run
RUN dos2unix /usr/local/bin/run && chmod +x /usr/local/bin/run

# 실험 작업 7종(kda-task)과 그 데이터, 라이브러리. 판은 11/9 실험 3, 12/01 작업 특성 측정과 같다.
# 데이터는 /usr/local/share/kda 아래 둔다(커널 소스, MNIST 는 root 읽기 전용). 사용자 PVC 를 처음 준비할 때 init 컨테이너가
# /usr 를 복사하고 /home 은 복사하지 않기 때문이다. 홈에는 작업 결과만 쓰므로 run 끝의 소유권 정리(find, chown)도 짧다.
# 파일 작업 입력(256MiB 파일, 4KiB 파일 5만 개)은 Filebench 를 setarch -R 로 돌려야 만들 수 있어(빌드 안에서는 막힐 수 있음)
# 이미지가 아니라 사용자 파드에서 한 번 만든다(sudo kda-task prep, 실험 전 준비 단계). Filebench 가 입력 파일을 다시 쓸 때
# 쓰기 가능으로 열기 때문에 입력 파일은 작업 사용자 소유로 둔다.
RUN apt-get update && apt-get install -y flex bison bc libelf-dev libssl-dev xz-utils autoconf automake libtool \
    && rm -rf /var/lib/apt/lists/*
ARG FILEBENCH_VERSION=1.5-alpha3
# Filebench 는 작업 스레드를 출발시킨 뒤(proc_create 의 잠금 풀기) "Running..." 을 찍고 나서야 연산별 집계를 0 으로 지운다
# (parser_run 등의 stats_clear). 주 프로세스가 그 사이 늦으면 이미 끝난 앞쪽 연산이 결과(IO Summary)에서 빠진다. 멈춤 조건
# (finishoncount)은 따로 세므로 실제 연산은 의도한 수만큼 하고 보고만 적게 나와, kda-task 의 횟수 검사가 실패(종료 코드 3)로 본다.
# 그래서 집계 지우기를 잠금 풀기 바로 앞으로 옮기고 "Running..." 뒤의 지우기는 뺀다. 패치가 안 먹으면 빌드를 멈춘다.
RUN mkdir /tmp/fbsrc && cd /tmp/fbsrc \
    && curl -fsSL https://codeload.github.com/filebench/filebench/tar.gz/refs/tags/${FILEBENCH_VERSION} | tar -xz --strip-components=1 \
    && perl -0pi -e 's/(\n\t\(void\) pthread_rwlock_unlock\(&filebench_shm->shm_run_lock\);\n\n\tfilebench_shm->shm_starttime)/\n\tstats_clear();$1/' procflow.c \
    && perl -0pi -e 's/(filebench_log\(LOG_INFO, "Running\.\.\."\);\n)\tstats_clear\(\);\n/$1/g' parser_gram.y \
    && test "$(grep -c 'stats_clear();' procflow.c)" = 1 \
    && perl -0ne 'exit 1 if /Running\.\.\."\);\n\tstats_clear/' parser_gram.y \
    && libtoolize -q && aclocal && autoheader && automake --add-missing && autoconf && ./configure -q \
    && make -s -j2 && make install > /dev/null && cd / && rm -rf /tmp/fbsrc
RUN python3 -m pip install --no-cache-dir 'pip==24.0' \
    && python3 -m pip install --no-cache-dir torch==2.4.1+cpu torchvision==0.19.1+cpu \
       --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple
ARG KERNEL_VERSION=6.6
RUN mkdir -p /usr/local/share/kda && cd /usr/local/share/kda \
    && curl -fsSL https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-${KERNEL_VERSION}.tar.xz | tar -xJ \
    && make -C linux-${KERNEL_VERSION} -s mrproper && chmod -R a-w linux-${KERNEL_VERSION}
COPY kda_mnist.py /usr/local/share/kda/mnist/kda_mnist.py
# 추론에 쓸 고정 모델은 이미지에서 한 번 학습해 모든 사용자가 같은 파일을 쓴다(학습 조건은 train 작업과 같다).
RUN cd /usr/local/share/kda/mnist && python3 kda_mnist.py download --data data \
    && python3 kda_mnist.py train --data data --iters 300 --batch 64 --threads 1 --out model_fixed.pt \
    && sha256sum model_fixed.pt
COPY kda-task /usr/local/bin/kda-task
RUN dos2unix /usr/local/bin/kda-task && chmod 755 /usr/local/bin/kda-task

USER dcuuser