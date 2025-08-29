#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenWrt系统诊断工具
通过SSH连接到OpenWrt设备，全面检查系统配置和日志
"""

import paramiko
import json
import re
import sys
import time
from datetime import datetime
from typing import Dict, List, Tuple, Any
import subprocess
import os

class OpenWrtDiagnostic:
    def __init__(self, host: str, username: str = 'root', password: str = None, key_file: str = None, port: int = 212):
        """
        初始化OpenWrt诊断工具
        
        Args:
            host: OpenWrt设备IP地址
            username: SSH用户名（默认为root）
            password: SSH密码
            key_file: SSH私钥文件路径
            port: SSH端口（默认22）
        """
        self.host = host
        self.username = username
        self.password = password
        self.key_file = key_file
        self.port = port
        self.ssh_client = None
        self.results = {
            'system_info': {},
            'network_config': {},
            'firewall_config': {},
            'wireless_config': {},
            'system_logs': {},
            'performance_stats': {},
            'issues': [],
            'recommendations': []
        }

    def connect(self) -> bool:
        """建立SSH连接"""
        try:
            self.ssh_client = paramiko.SSHClient()
            self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            if self.key_file and os.path.exists(self.key_file):
                self.ssh_client.connect(
                    hostname=self.host,
                    port=self.port,
                    username=self.username,
                    key_filename=self.key_file,
                    timeout=10
                )
            else:
                self.ssh_client.connect(
                    hostname=self.host,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    timeout=10
                )
            print(f"✓ 成功连接到 {self.host}")
            return True
        except Exception as e:
            print(f"✗ 连接失败: {e}")
            return False

    def execute_command(self, command: str) -> Tuple[str, str, int]:
        """执行SSH命令"""
        try:
            stdin, stdout, stderr = self.ssh_client.exec_command(command)
            stdout_data = stdout.read().decode('utf-8', errors='ignore')
            stderr_data = stderr.read().decode('utf-8', errors='ignore')
            return stdout_data, stderr_data, stdout.channel.recv_exit_status()
        except Exception as e:
            return "", str(e), -1

    def get_system_info(self):
        """获取系统基本信息"""
        print("📊 检查系统信息...")
        
        commands = {
            'hostname': 'uname -n',
            'kernel': 'uname -r',
            'uptime': 'uptime',
            'version': 'cat /etc/openwrt_release',
            'memory': 'free -m',
            'disk': 'df -h',
            'cpu': 'cat /proc/cpuinfo | grep -E "(model name|Hardware|cpu model)"',
            'load': 'cat /proc/loadavg'
        }
        
        for key, cmd in commands.items():
            stdout, stderr, exit_code = self.execute_command(cmd)
            self.results['system_info'][key] = {
                'output': stdout.strip(),
                'error': stderr.strip() if stderr else None,
                'exit_code': exit_code
            }

    def check_network_config(self):
        """检查网络配置"""
        print("🌐 检查网络配置...")
        
        commands = {
            'interfaces': 'cat /etc/config/network',
            'ip_addresses': 'ip addr show',
            'routes': 'ip route',
            'dns': 'cat /etc/resolv.conf',
            'dhcp': 'cat /etc/config/dhcp',
            'network_status': '/etc/init.d/network status'
        }
        
        for key, cmd in commands.items():
            stdout, stderr, exit_code = self.execute_command(cmd)
            self.results['network_config'][key] = {
                'output': stdout.strip(),
                'error': stderr.strip() if stderr else None,
                'exit_code': exit_code
            }

    def check_firewall_config(self):
        """检查防火墙配置"""
        print("🔥 检查防火墙配置...")
        
        commands = {
            'firewall_config': 'cat /etc/config/firewall',
            'iptables_rules': 'iptables -L -n -v',
            'firewall_status': '/etc/init.d/firewall status',
            'nat_rules': 'iptables -t nat -L -n -v'
        }
        
        for key, cmd in commands.items():
            stdout, stderr, exit_code = self.execute_command(cmd)
            self.results['firewall_config'][key] = {
                'output': stdout.strip(),
                'error': stderr.strip() if stderr else None,
                'exit_code': exit_code
            }

    def check_wireless_config(self):
        """检查无线网络配置"""
        print("📶 检查无线配置...")
        
        commands = {
            'wireless_config': 'cat /etc/config/wireless',
            'wifi_status': 'wifi status',
            'iwinfo': 'iwinfo',
            'wireless_scan': 'iwlist scanning 2>/dev/null | grep -E "(ESSID|Quality|Signal)" | head -20'
        }
        
        for key, cmd in commands.items():
            stdout, stderr, exit_code = self.execute_command(cmd)
            self.results['wireless_config'][key] = {
                'output': stdout.strip(),
                'error': stderr.strip() if stderr else None,
                'exit_code': exit_code
            }

    def check_system_logs(self):
        """检查系统日志"""
        print("📋 检查系统日志...")
        
        commands = {
            'kernel_log': 'dmesg | tail -50',
            'system_log': 'logread | tail -100',
            'auth_log': 'grep -i auth /var/log/messages 2>/dev/null | tail -20 || echo "No auth log found"',
            'error_log': 'logread | grep -i error | tail -20',
            'warning_log': 'logread | grep -i warning | tail -20'
        }
        
        for key, cmd in commands.items():
            stdout, stderr, exit_code = self.execute_command(cmd)
            self.results['system_logs'][key] = {
                'output': stdout.strip(),
                'error': stderr.strip() if stderr else None,
                'exit_code': exit_code
            }

    def check_performance(self):
        """检查性能统计"""
        print("⚡ 检查系统性能...")
        
        commands = {
            'processes': 'ps aux | sort -nr -k 3 | head -10',
            'memory_usage': 'cat /proc/meminfo',
            'network_stats': 'cat /proc/net/dev',
            'temperature': 'cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null || echo "Temperature not available"',
            'interrupts': 'cat /proc/interrupts | head -20'
        }
        
        for key, cmd in commands.items():
            stdout, stderr, exit_code = self.execute_command(cmd)
            self.results['performance_stats'][key] = {
                'output': stdout.strip(),
                'error': stderr.strip() if stderr else None,
                'exit_code': exit_code
            }

    def analyze_issues(self):
        """分析潜在问题"""
        print("🔍 分析潜在问题...")
        
        issues = []
        recommendations = []
        
        # 检查内存使用率
        memory_info = self.results['system_info'].get('memory', {}).get('output', '')
        if memory_info:
            lines = memory_info.split('\n')
            for line in lines:
                if 'Mem:' in line:
                    parts = line.split()
                    if len(parts) >= 3:
                        total = int(parts[1])
                        used = int(parts[2])
                        usage_percent = (used / total) * 100
                        if usage_percent > 90:
                            issues.append(f"内存使用率过高: {usage_percent:.1f}%")
                            recommendations.append("考虑关闭不必要的服务或增加交换空间")
                        elif usage_percent > 80:
                            issues.append(f"内存使用率较高: {usage_percent:.1f}%")
        
        # 检查磁盘空间
        disk_info = self.results['system_info'].get('disk', {}).get('output', '')
        for line in disk_info.split('\n'):
            if '%' in line and 'Use%' not in line:
                parts = line.split()
                if len(parts) >= 5:
                    usage = parts[4].replace('%', '')
                    if usage.isdigit():
                        usage_percent = int(usage)
                        if usage_percent > 90:
                            issues.append(f"磁盘空间不足: {parts[5]} 使用率 {usage_percent}%")
                            recommendations.append(f"清理 {parts[5]} 分区的不必要文件")
        
        # 检查系统负载
        load_info = self.results['system_info'].get('load', {}).get('output', '')
        if load_info:
            load_avg = load_info.split()[0]
            try:
                load_val = float(load_avg)
                if load_val > 2.0:
                    issues.append(f"系统负载过高: {load_val}")
                    recommendations.append("检查CPU密集型进程，考虑优化或升级硬件")
            except ValueError:
                pass
        
        # 检查网络配置问题
        network_config = self.results['network_config'].get('interfaces', {}).get('output', '')
        if 'option proto' not in network_config:
            issues.append("网络接口配置可能不完整")
            recommendations.append("检查 /etc/config/network 文件的接口配置")
        
        # 检查防火墙状态
        firewall_status = self.results['firewall_config'].get('firewall_status', {})
        if firewall_status.get('exit_code') != 0:
            issues.append("防火墙服务状态异常")
            recommendations.append("重启防火墙服务: /etc/init.d/firewall restart")
        
        # 检查日志中的错误
        error_log = self.results['system_logs'].get('error_log', {}).get('output', '')
        if error_log and len(error_log.split('\n')) > 1:
            issues.append(f"发现 {len(error_log.split('\n'))} 条错误日志")
            recommendations.append("查看详细错误日志并解决相关问题")
        
        # 检查无线网络配置
        wireless_config = self.results['wireless_config'].get('wireless_config', {}).get('output', '')
        if wireless_config and 'option disabled' in wireless_config and "'1'" in wireless_config:
            issues.append("部分无线网络接口被禁用")
            recommendations.append("检查无线配置，启用必要的无线接口")
        
        self.results['issues'] = issues
        self.results['recommendations'] = recommendations

    def use_aichat_analysis(self, summary_text: str) -> str:
        """使用aichat进行AI分析"""
        print("🤖 使用AI进行深度分析...")
        
        try:
            # 创建临时文件保存分析内容
            temp_file = "openwrt_analysis_temp.txt"
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(summary_text)
            
            # 构建aichat命令
            prompt = f"""请分析以下OpenWrt系统诊断报告，提供专业的配置建议和问题解决方案：

{summary_text}

请从以下角度进行分析：
1. 系统安全性评估
2. 网络配置优化建议
3. 性能调优建议
4. 潜在风险识别
5. 维护建议

请用中文回复，格式化输出。"""
            
            # 调用aichat
            result = subprocess.run([
                'aichat', 
                '-m', 'claude-3.5-sonnet',  # 可根据需要调整模型
                prompt
            ], capture_output=True, text=True, encoding='utf-8')
            
            if result.returncode == 0:
                ai_analysis = result.stdout.strip()
                # 清理临时文件
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                return ai_analysis
            else:
                print(f"AI分析失败: {result.stderr}")
                return "AI分析不可用"
                
        except FileNotFoundError:
            print("未找到aichat命令，请确保已正确安装")
            return "AI分析工具未安装"
        except Exception as e:
            print(f"AI分析出错: {e}")
            return f"AI分析出错: {e}"

    def generate_report(self) -> str:
        """生成诊断报告"""
        print("📄 生成诊断报告...")
        
        report = []
        report.append("=" * 60)
        report.append("OpenWrt 系统诊断报告")
        report.append("=" * 60)
        report.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"目标设备: {self.host}")
        report.append("")
        
        # 系统信息摘要
        report.append("📊 系统信息摘要")
        report.append("-" * 30)
        hostname = self.results['system_info'].get('hostname', {}).get('output', 'Unknown')
        kernel = self.results['system_info'].get('kernel', {}).get('output', 'Unknown')
        uptime = self.results['system_info'].get('uptime', {}).get('output', 'Unknown')
        
        report.append(f"主机名: {hostname}")
        report.append(f"内核版本: {kernel}")
        report.append(f"运行时间: {uptime}")
        report.append("")
        
        # 问题和建议
        report.append("⚠️  发现的问题")
        report.append("-" * 30)
        if self.results['issues']:
            for i, issue in enumerate(self.results['issues'], 1):
                report.append(f"{i}. {issue}")
        else:
            report.append("未发现明显问题")
        report.append("")
        
        report.append("💡 改进建议")
        report.append("-" * 30)
        if self.results['recommendations']:
            for i, rec in enumerate(self.results['recommendations'], 1):
                report.append(f"{i}. {rec}")
        else:
            report.append("系统运行良好，无特殊建议")
        report.append("")
        
        # 详细信息
        report.append("📋 详细检查结果")
        report.append("-" * 30)
        
        sections = [
            ('系统信息', 'system_info'),
            ('网络配置', 'network_config'),
            ('防火墙配置', 'firewall_config'),
            ('无线配置', 'wireless_config'),
            ('系统日志', 'system_logs'),
            ('性能统计', 'performance_stats')
        ]
        
        for section_name, section_key in sections:
            report.append(f"\n{section_name}:")
            section_data = self.results.get(section_key, {})
            for key, data in section_data.items():
                if data.get('output'):
                    output_lines = data['output'].split('\n')[:10]  # 限制行数
                    report.append(f"  {key}:")
                    for line in output_lines:
                        report.append(f"    {line}")
                    if len(data['output'].split('\n')) > 10:
                        report.append("    ...")
                    report.append("")
        
        report_text = '\n'.join(report)
        
        # 使用AI分析
        ai_analysis = self.use_aichat_analysis(report_text)
        if ai_analysis and ai_analysis != "AI分析不可用":
            report.append("\n" + "=" * 60)
            report.append("🤖 AI 深度分析")
            report.append("=" * 60)
            report.append(ai_analysis)
        
        return '\n'.join(report)

    def save_report(self, report: str, filename: str = None):
        """保存报告到文件"""
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"openwrt_diagnostic_{self.host}_{timestamp}.txt"
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report)
            print(f"✓ 报告已保存到: {filename}")
        except Exception as e:
            print(f"✗ 保存报告失败: {e}")

    def run_full_diagnostic(self):
        """运行完整诊断"""
        if not self.connect():
            return None
        
        try:
            print(f"开始诊断 OpenWrt 设备: {self.host}")
            print("-" * 50)
            
            self.get_system_info()
            self.check_network_config()
            self.check_firewall_config()
            self.check_wireless_config()
            self.check_system_logs()
            self.check_performance()
            self.analyze_issues()
            
            report = self.generate_report()
            self.save_report(report)
            
            print("\n" + "=" * 50)
            print("诊断完成！")
            print("=" * 50)
            
            return report
            
        finally:
            if self.ssh_client:
                self.ssh_client.close()

def main():
    """主函数"""
    print("OpenWrt 系统诊断工具")
    print("=" * 30)
    
    # 配置参数 - 请根据实际情况修改
    host = input("请输入OpenWrt设备IP地址: ").strip()
    if not host:
        print("IP地址不能为空")
        return
    
    username = input("用户名 (默认: root): ").strip() or 'root'
    
    # 选择认证方式
    auth_method = input("认证方式 (1: 密码, 2: SSH密钥): ").strip()
    
    password = None
    key_file = None
    
    if auth_method == '2':
        key_file = input("SSH私钥文件路径: ").strip()
        if not key_file or not os.path.exists(key_file):
            print("私钥文件不存在，切换到密码认证")
            auth_method = '1'
    
    if auth_method != '2':
        import getpass
        password = getpass.getpass("请输入密码: ")
    
    port = input("SSH端口 (默认: 22): ").strip()
    port = int(port) if port.isdigit() else 22
    
    # 创建诊断实例并运行
    diagnostic = OpenWrtDiagnostic(
        host=host,
        username=username,
        password=password,
        key_file=key_file,
        port=port
    )
    
    diagnostic.run_full_diagnostic()

if __name__ == "__main__":
    main()
