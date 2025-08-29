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
import yaml
from datetime import datetime
from typing import Dict, List, Tuple, Any
import subprocess
import os
from pathlib import Path

class OpenWrtDiagnostic:
    def __init__(self, host: str, username: str = 'root', password: str = None, key_file: str = None, port: int = 22):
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
        self.aichat_config = self.load_aichat_config()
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

    def load_aichat_config(self) -> Dict[str, Any]:
        """加载aichat配置文件"""
        config_paths = [
            Path.home() / "AppData" / "Roaming" / "aichat" / "config.yaml",  # Windows
            Path.home() / ".config" / "aichat" / "config.yaml",  # Linux
            Path.home() / "Library" / "Application Support" / "aichat" / "config.yaml",  # macOS
        ]
        
        config = {
            'model': 'gpt-3.5-turbo',  # 默认模型
            'api_base': None,
            'api_key': None,
            'temperature': 0.7,
            'max_tokens': 2000
        }
        
        for config_path in config_paths:
            if config_path.exists():
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        yaml_config = yaml.safe_load(f)
                        if yaml_config:
                            config.update(yaml_config)
                            print(f"✓ 加载aichat配置: {config_path}")
                            break
                except Exception as e:
                    print(f"⚠ 读取配置文件失败 {config_path}: {e}")
                    continue
        else:
            print("⚠ 未找到aichat配置文件，使用默认配置")
        
        return config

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

    def use_aichat_analysis(self, summary_text: str, selected_model: str = None) -> str:
        """使用aichat进行AI分析"""
        print("🤖 使用AI进行深度分析...")
        
        try:
            # 选择模型
            if not selected_model:
                selected_model = self.aichat_config.get('model', 'gpt-3.5-turbo')
            
            # 创建临时文件保存分析内容
            temp_file = f"openwrt_analysis_{int(time.time())}.txt"
            
            # 构建详细的分析提示
            prompt = f"""作为一名资深的网络工程师和OpenWrt专家，请分析以下OpenWrt系统诊断报告，提供专业的配置建议和问题解决方案。

=== 诊断报告 ===
{summary_text}

请从以下角度进行深入分析，并提供具体的解决方案：

## 1. 系统安全性评估
- 检查防火墙规则的有效性
- 识别潜在的安全漏洞
- SSH和远程访问安全性
- 网络服务暴露风险

## 2. 网络配置优化建议
- WAN/LAN接口配置优化
- DHCP服务器配置建议
- DNS设置优化
- 路由表分析

## 3. 无线网络优化
- WiFi信号强度和信道优化
- 安全加密设置
- 多频段配置建议
- 客户端连接优化

## 4. 系统性能调优
- 内存使用优化
- CPU负载分析
- 存储空间管理
- 系统服务优化

## 5. 潜在风险识别
- 硬件故障风险
- 配置错误风险
- 网络安全风险
- 系统稳定性风险

## 6. 维护建议
- 定期维护任务
- 监控建议
- 备份策略
- 升级建议

请提供具体的命令和配置文件修改建议，用中文详细回复。每个建议都要包含：
- 问题描述
- 影响分析  
- 具体解决步骤
- 预期效果

格式要求：使用清晰的标题和段落，便于阅读和实施。"""

            # 尝试不同的aichat调用方式
            aichat_commands = [
                # 方式1: 使用指定模型
                ['aichat', '-m', selected_model, prompt],
                # 方式2: 使用配置文件中的默认模型
                ['aichat', prompt],
                # 方式3: 使用role和model参数
                ['aichat', '--role', 'assistant', '-m', selected_model, prompt]
            ]
            
            ai_analysis = None
            for cmd in aichat_commands:
                try:
                    print(f"尝试使用命令: {' '.join(cmd[:3])}...")
                    result = subprocess.run(cmd, 
                                          capture_output=True, 
                                          text=True, 
                                          encoding='utf-8',
                                          timeout=120)  # 2分钟超时
                    
                    if result.returncode == 0 and result.stdout.strip():
                        ai_analysis = result.stdout.strip()
                        print(f"✓ AI分析成功完成 (模型: {selected_model})")
                        break
                    else:
                        print(f"命令失败: {result.stderr}")
                        continue
                        
                except subprocess.TimeoutExpired:
                    print("AI分析超时，尝试其他方式...")
                    continue
                except Exception as e:
                    print(f"命令执行出错: {e}")
                    continue
            
            # 清理临时文件
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except:
                    pass
            
            if ai_analysis:
                return ai_analysis
            else:
                return self.generate_fallback_analysis(summary_text)
                
        except FileNotFoundError:
            print("⚠ 未找到aichat命令，请确保已正确安装")
            return self.generate_fallback_analysis(summary_text)
        except Exception as e:
            print(f"⚠ AI分析出错: {e}")
            return self.generate_fallback_analysis(summary_text)

    def generate_fallback_analysis(self, summary_text: str) -> str:
        """生成备用分析（当AI不可用时）"""
        analysis = []
        analysis.append("📊 基础分析报告 (AI分析不可用)")
        analysis.append("=" * 50)
        
        # 基于规则的简单分析
        if "内存使用率过高" in summary_text:
            analysis.append("\n🔴 内存问题:")
            analysis.append("- 内存使用率超过安全阈值")
            analysis.append("- 建议: 重启不必要的服务，清理缓存")
            analysis.append("- 命令: /etc/init.d/服务名 stop")
        
        if "磁盘空间不足" in summary_text:
            analysis.append("\n🔴 存储问题:")
            analysis.append("- 磁盘空间不足可能影响系统稳定性")  
            analysis.append("- 建议: 清理日志文件和临时文件")
            analysis.append("- 命令: logread -f > /dev/null && > /var/log/messages")
        
        if "系统负载过高" in summary_text:
            analysis.append("\n🔴 性能问题:")
            analysis.append("- 系统负载超过正常范围")
            analysis.append("- 建议: 检查CPU密集型进程")
            analysis.append("- 命令: top -n 1 | head -20")
        
        if "防火墙服务状态异常" in summary_text:
            analysis.append("\n🔴 防火墙问题:")
            analysis.append("- 防火墙服务未正常运行")
            analysis.append("- 建议: 重启防火墙服务")
            analysis.append("- 命令: /etc/init.d/firewall restart")
        
        # 通用建议
        analysis.append("\n💡 通用维护建议:")
        analysis.append("- 定期重启设备以释放内存")
        analysis.append("- 监控系统日志，及时发现问题")  
        analysis.append("- 保持固件更新到最新稳定版本")
        analysis.append("- 定期备份重要配置文件")
        
        return "\n".join(analysis)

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
        print("\n🤖 准备进行AI分析...")
        
        # 选择AI模型
        available_models = self.get_available_models()
        selected_model = None
        
        if available_models:
            print("可用的AI模型:")
            for i, model in enumerate(available_models[:5], 1):  # 显示前5个
                print(f"  {i}. {model}")
            print(f"  0. 使用默认模型 ({self.aichat_config.get('model', 'gpt-3.5-turbo')})")
            
            try:
                choice = input("请选择模型 (回车使用默认): ").strip()
                if choice.isdigit() and 1 <= int(choice) <= len(available_models):
                    selected_model = available_models[int(choice) - 1]
                elif choice == '0' or choice == '':
                    selected_model = self.aichat_config.get('model', 'gpt-3.5-turbo')
            except:
                selected_model = self.aichat_config.get('model', 'gpt-3.5-turbo')
        
        ai_analysis = self.use_aichat_analysis(report_text, selected_model)
        if ai_analysis and "AI分析不可用" not in ai_analysis:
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

    def get_available_models(self) -> List[str]:
        """获取可用的AI模型列表"""
        try:
            result = subprocess.run(['aichat', '--list-models'], 
                                  capture_output=True, text=True, encoding='utf-8')
            if result.returncode == 0:
                models = []
                for line in result.stdout.split('\n'):
                    line = line.strip()
                    if line and not line.startswith('#') and not line.startswith('Available'):
                        # 提取模型名称
                        if ':' in line:
                            model_name = line.split(':')[0].strip()
                        else:
                            model_name = line.split()[0] if line.split() else line
                        if model_name and model_name not in models:
                            models.append(model_name)
                return models
            else:
                return ['gpt-3.5-turbo', 'gpt-4', 'claude-3-sonnet', 'claude-3.5-sonnet']
        except Exception:
            return ['gpt-3.5-turbo', 'gpt-4', 'claude-3-sonnet', 'claude-3.5-sonnet']

def show_aichat_info():
    """显示aichat配置信息"""
    print("\n" + "=" * 50)
    print("🤖 AIChat 配置信息")
    print("=" * 50)
    
    # 检查aichat安装
    try:
        result = subprocess.run(['aichat', '--version'], 
                              capture_output=True, text=True, encoding='utf-8')
        if result.returncode == 0:
            print(f"✓ AIChat版本: {result.stdout.strip()}")
        else:
            print("✗ AIChat未正确安装")
            return False
    except FileNotFoundError:
        print("✗ 未找到aichat命令")
        return False
    
    # 查找配置文件
    config_paths = [
        Path.home() / "AppData" / "Roaming" / "aichat" / "config.yaml",
        Path.home() / ".config" / "aichat" / "config.yaml",
        Path.home() / "Library" / "Application Support" / "aichat" / "config.yaml",
    ]
    
    config_found = False
    for config_path in config_paths:
        if config_path.exists():
            print(f"✓ 配置文件: {config_path}")
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    if config:
                        print(f"  - 默认模型: {config.get('model', '未设置')}")
                        print(f"  - API基础URL: {config.get('api_base', '默认')}")
                        if 'clients' in config:
                            print(f"  - 配置的客户端数量: {len(config['clients'])}")
            except Exception as e:
                print(f"  - 读取配置出错: {e}")
            config_found = True
            break
    
    if not config_found:
        print("⚠ 未找到配置文件")
    
    # 获取可用模型
    try:
        result = subprocess.run(['aichat', '--list-models'], 
                              capture_output=True, text=True, encoding='utf-8')
        if result.returncode == 0:
            models = []
            for line in result.stdout.split('\n')[:10]:  # 只显示前10个
                line = line.strip()
                if line and not line.startswith('#') and not line.startswith('Available'):
                    models.append(line)
            if models:
                print("✓ 可用模型 (前10个):")
                for model in models:
                    print(f"  - {model}")
        else:
            print("⚠ 无法获取模型列表")
    except:
        print("⚠ 无法检查可用模型")
    
    return True

def main():
    """主函数"""
    print("OpenWrt 系统诊断工具")
    print("=" * 30)
    
    # 显示aichat信息
    aichat_available = show_aichat_info()
    
    if not aichat_available:
        print("\n⚠ 警告: AIChat不可用，将跳过AI分析功能")
        proceed = input("是否继续基础诊断? (y/N): ").strip().lower()
        if proceed != 'y':
            return
    
    print("\n" + "=" * 50)
    print("📋 设备连接配置")
    print("=" * 50)
    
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
