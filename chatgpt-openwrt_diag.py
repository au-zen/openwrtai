#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenWrt 全面体检助手 (Windows + aichat)

功能概述：
1) 通过 SSH 连接到 OpenWrt，批量采集配置、状态与日志。
2) 将采集结果保存为本地文本与JSON（便于追踪与再次分析）。
3) 若本机已安装 aichat（Windows 可用），把采集内容喂给 aichat，请求结构化诊断、问题定位与修改建议（uci 命令）。

用法示例：
  python openwrt_diag.py --host 192.168.1.1 --user root \
      --save-dir ./openwrt_report --run-aichat

常用可选项：
  --port 22                SSH 端口
  --password ********      使用密码（或用 --key 指定私钥）
  --key C:\\path\\to\\id_rsa  指定私钥文件
  --ssh-binary ssh         强制使用系统 ssh（找不到 paramiko 时会自动尝试）
  --run-aichat             采集完成后，自动调用 aichat 生成诊断报告
  --aichat-args "-m qwen2.5:latest"   透传给 aichat 的附加参数
  --timeout 20             单条命令超时时间（秒）

依赖说明：
- 推荐：系统已安装 OpenSSH 客户端（ssh）。
- 可选：pip install paramiko（若未安装 ssh，也可用 paramiko 直连）。
- 必需（若启用 AI 分析）：本机可执行 aichat 命令，并已正确配置模型/密钥。

作者：ChatGPT（生成）
"""

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from typing import Dict, List, Tuple, Optional

# ----------------------------- 工具函数 -----------------------------

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def which(cmd: str) -> Optional[str]:
    return shutil.which(cmd)


# ----------------------------- SSH 执行器 -----------------------------
class SSHRunner:
    """一个小型的 SSH 执行封装，优先使用 paramiko；若不可用则回退到系统 ssh。"""

    def __init__(self, host: str, port: int, user: str,
                 password: Optional[str] = None, key_path: Optional[str] = None,
                 ssh_binary: Optional[str] = None, timeout: int = 20):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.key_path = key_path
        self.timeout = timeout
        self._use_paramiko = False
        self._ssh_binary = ssh_binary

        # 决策：能用 paramiko 就用；否则看能否找到系统 ssh
        try:
            import paramiko  # noqa: F401
            self._use_paramiko = True
        except Exception:
            self._use_paramiko = False

        if not self._use_paramiko:
            # 检查系统 ssh
            if not self._ssh_binary:
                self._ssh_binary = which("ssh")
            else:
                self._ssh_binary = which(self._ssh_binary)
            if not self._ssh_binary:
                raise RuntimeError(
                    "未找到 paramiko 且系统未安装 ssh。请安装 OpenSSH 客户端，或 pip install paramiko")

    def run(self, cmd: str) -> Tuple[int, str, str]:
        if self._use_paramiko:
            return self._run_paramiko(cmd)
        return self._run_ssh_binary(cmd)

    # --- 使用 paramiko 执行 ---
    def _run_paramiko(self, cmd: str) -> Tuple[int, str, str]:
        import paramiko
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            if self.key_path:
                pkey = None
                try:
                    pkey = paramiko.RSAKey.from_private_key_file(self.key_path)
                except Exception:
                    # 可能是 ed25519
                    try:
                        pkey = paramiko.Ed25519Key.from_private_key_file(self.key_path)
                    except Exception:
                        pkey = None
                client.connect(self.host, port=self.port, username=self.user,
                               password=self.password, pkey=pkey, timeout=self.timeout)
            else:
                client.connect(self.host, port=self.port, username=self.user,
                               password=self.password, timeout=self.timeout)
            stdin, stdout, stderr = client.exec_command(cmd, timeout=self.timeout)
            out = stdout.read().decode(errors="ignore")
            err = stderr.read().decode(errors="ignore")
            rc = stdout.channel.recv_exit_status()
            return rc, out, err
        finally:
            try:
                client.close()
            except Exception:
                pass

    # --- 使用系统 ssh 执行 ---
    def _run_ssh_binary(self, cmd: str) -> Tuple[int, str, str]:
        # -o BatchMode=yes 避免交互；-o StrictHostKeyChecking=no 首次连接自动接受
        base = [self._ssh_binary, "-p", str(self.port),
                "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
                f"{self.user}@{self.host}", cmd]
        if self.key_path:
            base = [self._ssh_binary, "-i", self.key_path, "-p", str(self.port),
                    "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
                    f"{self.user}@{self.host}", cmd]
        # Windows 中文环境下，确保不损坏编码
        proc = subprocess.Popen(base, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = proc.communicate(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
        out_s = out.decode("utf-8", errors="ignore")
        err_s = err.decode("utf-8", errors="ignore")
        return proc.returncode, out_s, err_s


# ----------------------------- 采集脚本 -----------------------------

CORE_CONFIG_FILES = [
    "/etc/os-release",
    "/etc/config/network",
    "/etc/config/wireless",
    "/etc/config/firewall",
    "/etc/config/dhcp",
    "/etc/config/system",
    "/etc/config/uhttpd",
    "/etc/config/dropbear",
    "/etc/config/sqm",
    "/etc/config/mwan3",
    "/etc/config/smartdns",
    "/etc/config/unbound",
    "/etc/config/pbr",
]

CORE_COMMANDS = [
    ("board", "ubus call system board"),
    ("release", "cat /etc/openwrt_release 2>/dev/null || true"),
    ("uci_all", "uci show || true"),
    ("interfaces_v4", "ip -4 addr; echo; ip -4 route"),
    ("interfaces_v6", "ip -6 addr; echo; ip -6 route || true"),
    ("ifstatus_lan", "ifstatus lan 2>/dev/null || true"),
    ("ifstatus_wan", "ifstatus wan 2>/dev/null || true"),
    ("ifstatus_wan6", "ifstatus wan6 2>/dev/null || true"),
    ("wifi_status", "wifi status 2>/dev/null || true"),
    ("iw", "iw dev 2>/dev/null || true; echo; iw reg get 2>/dev/null || true"),
    ("routes", "ip rule show; echo; ip -d route show table all"),
    ("dns", "cat /etc/resolv.conf; echo; cat /tmp/resolv.conf* 2>/dev/null || true"),
    ("firewall", "nft list ruleset 2>/dev/null || iptables-save 2>/dev/null || true"),
    ("services_enabled", "for s in /etc/init.d/*; do $s enabled && echo enabled:$(basename $s); done"),
    ("listening", "ss -ltnp 2>/dev/null || netstat -ltnp 2>/dev/null || true"),
    ("process", "ps w"),
    ("storage", "df -h; echo; mount"),
    ("memory", "free -h; echo; cat /proc/meminfo"),
    ("cpu", "cat /proc/cpuinfo"),
    ("kernel", "uname -a"),
    ("log_important", "logread | grep -iE 'error|fail|critical|timeout|drop|refused' -n || true"),
    ("log_all", "logread 2>/dev/null || true"),
    ("dmesg", "dmesg 2>/dev/null || true"),
]


def collect(runner: SSHRunner, save_dir: str, timeout: int) -> Dict[str, Dict[str, str]]:
    data: Dict[str, Dict[str, str]] = {"files": {}, "commands": {}}

    # 采集核心配置文件
    for path in CORE_CONFIG_FILES:
        rc, out, err = runner.run(f"cat {path} 2>/dev/null || true")
        data["files"][path] = out.strip()

    # 采集命令输出
    for name, cmd in CORE_COMMANDS:
        rc, out, err = runner.run(cmd)
        data["commands"][name] = out.strip() if out else err.strip()

    # 额外：列出 /etc/config 下所有文件（便于发现未覆盖项）
    rc, out, err = runner.run("ls -1 /etc/config 2>/dev/null || true")
    data["commands"]["etc_config_list"] = out.strip()

    # 保存
    ensure_dir(save_dir)
    json_path = os.path.join(save_dir, "bundle.json")
    txt_path = os.path.join(save_dir, "bundle.txt")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("# OpenWrt 采集包\n")
        f.write(f"生成时间: {datetime.now().isoformat()}\n\n")
        f.write("## 配置文件\n")
        for p, content in data["files"].items():
            f.write(f"\n### FILE {p}\n\n")
            f.write(content + "\n")
        f.write("\n## 命令输出\n")
        for name, content in data["commands"].items():
            f.write(f"\n### CMD {name}\n\n")
            f.write(content + "\n")

    return data


AICHAT_PROMPT = (
    "你是OpenWrt资深诊断工程师。请基于我提供的完整采集包，按如下结构输出严格的中文报告：\n"
    "1) 摘要（3-8条要点，先列致命/高危）。\n"
    "2) 关键问题清单（表格：级别|模块|症状|证据|可能原因|影响）。\n"
    "3) 逐项详细分析（引用证据片段）。\n"
    "4) 修改建议（分步骤给出可直接执行的 uci 命令/配置片段；每步含回滚指引）。\n"
    "5) 验证与回归测试（给出具体命令：如 ifstatus/ubus/nft/日志过滤）。\n"
    "6) 进一步优化建议（如DNS、DHCP、Firewall、WIFI、SQM、MWAN、PBR、安全加固等）。\n"
    "请避免无根据猜测，凡是结论必须贴出采集证据位置与关键行号。"
)


def run_aichat(bundle_txt: str, aichat_args: str = "") -> Tuple[int, str, str]:
    exe = which("aichat")
    if not exe:
        raise RuntimeError("未找到 aichat 可执行程序，请确认已在 Windows 上安装并加入 PATH。")

    # Windows 下用管道将 bundle.txt 喂给 aichat 的标准输入
    # aichat 用法因版本而异，这里采用：aichat [args] "<prompt>"
    cmd = [exe]
    if aichat_args:
        # 简单拆分参数串
        cmd += aichat_args.split()
    cmd += [AICHAT_PROMPT]

    with open(bundle_txt, "rb") as fin:
        proc = subprocess.Popen(cmd, stdin=fin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = proc.communicate()
    # 不强制假定编码，尽量保持兼容
    out_s = out.decode("utf-8", errors="ignore") if out else ""
    err_s = err.decode("utf-8", errors="ignore") if err else ""
    return proc.returncode, out_s, err_s


# ----------------------------- 主流程 -----------------------------

def main():
    parser = argparse.ArgumentParser(description="OpenWrt 全面体检助手（采集 & aichat 诊断）")
    parser.add_argument("--host", required=True, help="OpenWrt 主机地址")
    parser.add_argument("--port", type=int, default=22, help="SSH 端口")
    parser.add_argument("--user", default="root", help="SSH 用户名")
    parser.add_argument("--password", default=None, help="SSH 密码")
    parser.add_argument("--key", default=None, help="SSH 私钥路径（可选）")
    parser.add_argument("--ssh-binary", default=None, help="强制指定系统 ssh 可执行文件（可选）")
    parser.add_argument("--timeout", type=int, default=20, help="单条命令超时秒数")
    parser.add_argument("--save-dir", default=None, help="采集结果保存目录（默认 ./openwrt_report_<time>）")
    parser.add_argument("--run-aichat", action="store_true", help="采集后调用 aichat 自动分析")
    parser.add_argument("--aichat-args", default="", help="透传给 aichat 的额外参数，如: -m qwen2.5:latest")

    args = parser.parse_args()

    out_dir = args.save_dir or os.path.abspath(f"openwrt_report_{timestamp()}")
    ensure_dir(out_dir)

    # 记录运行环境
    with open(os.path.join(out_dir, "env.txt"), "w", encoding="utf-8") as f:
        f.write(f"Platform: {platform.platform()}\n")
        f.write(f"Python : {sys.version}\n")
        f.write(f"Time   : {datetime.now().isoformat()}\n")

    runner = SSHRunner(
        host=args.host, port=args.port, user=args.user,
        password=args.password, key_path=args.key,
        ssh_binary=args.ssh_binary, timeout=args.timeout
    )

    print("[+] 正在采集 OpenWrt 配置与日志…")
    data = collect(runner, out_dir, args.timeout)
    bundle_txt = os.path.join(out_dir, "bundle.txt")
    bundle_json = os.path.join(out_dir, "bundle.json")

    print(f"[+] 采集完成，保存于: {out_dir}")

    if args.run_aichat:
        print("[+] 正在调用 aichat 生成诊断报告…（根据模型与内容多少，耗时取决于本机/网络）")
        try:
            rc, out_s, err_s = run_aichat(bundle_txt, args.aichat_args)
            report_path = os.path.join(out_dir, "AI_诊断报告.md")
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(out_s if out_s else "(aichat 无输出)\n")
                if err_s:
                    f.write("\n\n---\n[aichat stderr]\n\n")
                    f.write(err_s)
            print(f"[+] 诊断报告已生成: {report_path}")
        except Exception as e:
            print(f"[!] aichat 调用失败：{e}")
            print("[i] 你仍可手动运行：\n    aichat \"<上面提示的诊断提示词>\" < {bundle_txt}")

    # 额外：打包 zip 便于分享/留档
    try:
        zip_base = out_dir.rstrip(os.sep)
        shutil.make_archive(zip_base, 'zip', out_dir)
        print(f"[+] 已打包压缩: {zip_base}.zip")
    except Exception as e:
        print(f"[!] 打包失败（可忽略）：{e}")

    print("[√] 完成。")


if __name__ == "__main__":
    main()
