"""실험 작업 train, infer: MNIST 작은 합성곱 신경망 학습과 추론(PyTorch CPU).

11/9 실험 3 의 e3_mnist.py 와 같은 내용이다. 사용자 파드 이미지의 /usr/local/share/kda/mnist 에 들어가고 kda-task 가 부른다.
신경망은 PyTorch 공식 예제(pytorch/examples mnist/main.py)의 Net 과 같다. 단계마다 걸린 초를 "E3_STAGE 이름 초" 로 찍는다.

    python3 kda_mnist.py download --data DIR
    python3 kda_mnist.py train --data DIR --iters N --batch B --threads T --out FILE
    python3 kda_mnist.py infer --data DIR --model FILE --images N --batch B --threads T --out FILE

infer 의 N 이 시험 자료(1만 장)보다 크면 시험 자료를 처음부터 다시 돈다.
"""
import argparse
import sys
import time


def stage(name, t0):
    print("E3_STAGE %s %.3f" % (name, time.time() - t0), flush=True)
    return time.time()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["download", "train", "infer"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--iters", type=int, default=0)
    ap.add_argument("--images", type=int, default=0)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--model", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    t = time.time()
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from torchvision import datasets, transforms
    t = stage("import", t)

    if a.mode == "download":
        datasets.MNIST(a.data, train=True, download=True)
        datasets.MNIST(a.data, train=False, download=True)
        print("E3_VERSIONS torch=%s torchvision=%s" % (torch.__version__, __import__("torchvision").__version__))
        return

    torch.manual_seed(a.seed)
    torch.set_num_threads(a.threads)

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.conv1 = nn.Conv2d(1, 32, 3, 1)
            self.conv2 = nn.Conv2d(32, 64, 3, 1)
            self.dropout1 = nn.Dropout(0.25)
            self.dropout2 = nn.Dropout(0.5)
            self.fc1 = nn.Linear(9216, 128)
            self.fc2 = nn.Linear(128, 10)

        def forward(self, x):
            x = F.relu(self.conv1(x))
            x = F.relu(self.conv2(x))
            x = F.max_pool2d(x, 2)
            x = self.dropout1(x)
            x = torch.flatten(x, 1)
            x = F.relu(self.fc1(x))
            x = self.dropout2(x)
            return F.log_softmax(self.fc2(x), dim=1)

    tf = transforms.Compose([transforms.ToTensor(), transforms.Normalize((0.1307,), (0.3081,))])
    train = a.mode == "train"
    ds = datasets.MNIST(a.data, train=train, download=False, transform=tf)
    loader = torch.utils.data.DataLoader(ds, batch_size=a.batch, shuffle=train, num_workers=0)
    t = stage("data", t)

    model = Net()
    if train:
        opt = torch.optim.Adadelta(model.parameters(), lr=1.0)
        model.train()
        done = 0
        while done < a.iters:
            for x, y in loader:
                opt.zero_grad()
                loss = F.nll_loss(model(x), y)
                loss.backward()
                opt.step()
                done += 1
                if done >= a.iters:
                    break
        t = stage("train", t)
        torch.save(model.state_dict(), a.out)
        t = stage("save", t)
        print("E3_LOSS %.4f" % loss.item())
        return

    model.load_state_dict(torch.load(a.model, weights_only=True))
    model.eval()
    t = stage("load", t)
    # 시험 자료(1만 장)보다 많이 요청하면 처음부터 다시 돈다(12/14, 작업량을 원격 30초에 맞추려고). 마지막 묶음은 남은 장수만큼 자른다.
    seen, correct, preds = 0, 0, []
    with torch.no_grad():
        while seen < a.images:
            for x, y in loader:
                left = a.images - seen
                if len(y) > left:
                    x, y = x[:left], y[:left]
                p = model(x).argmax(dim=1)
                correct += int((p == y).sum())
                preds.extend(p.tolist())
                seen += len(y)
                if seen >= a.images:
                    break
    t = stage("infer", t)
    with open(a.out, "w") as f:
        f.write("\n".join(map(str, preds)) + "\n")
    t = stage("write", t)
    print("E3_ACC %d/%d" % (correct, seen))


if __name__ == "__main__":
    sys.exit(main())
