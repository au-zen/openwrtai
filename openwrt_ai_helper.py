#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenWrt AI配置检查助手
结合SSH和aichat来辅助OpenWrt路由器配置检查和管理
"""

import subprocess
import json
import sys
import os
import argparse
from datetime import datetime

class OpenWrtAIHelper:
    def __init__(self, host, port=22, username="root"):
        self.host = host
        self.port = port
        self.username = username
        self.ssh_cmd_base = f"ssh {username}@{host} -p {port}"
        
    def run_ssh_command(self, command):
        """在OpenWrt设备上执行SSH命令"""
        try:
            full_cmd = f'{self.ssh_cmd_base} "{command}"'
            print(f"执行命令: {command}")
            result = subprocess.run(full_cmd, shell=True, capture_output=True, text=True)
            return {
                'success': result.returncode == 0,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'command': command
            }
        except Exception as e:
            return {
                'success': False,
                'stdout': '',
                'stderr': str(e),
                'command': command
            }
    
    def call_aichat(self, prompt, context=""):
        """调用aichat获取AI建议"""
        try:
            full_prompt = f"""
你是一个OpenWrt网络配置专家。请分析以下信息并提供建议：

上下文信息：
{context}

用户问题或需要分析的内容：
{prompt}

请提供：
1. 配置分析
2. 潜在问题识别  
3. 优化建议
4. 具体的UCI命令（如需要）

请用中文回答。
"""
            # 调用aichat命令
            result = subprocess.run(['aichat', full_prompt], capture_output=True, text=True)
            return {
                'success': result.returncode == 0,
                'response': result.stdout,
                'error': result.stderr
            }
        except Exception as e:
            return {
                'success': False,
                'response': '',
                'error': str(e)
            }
    
    def get_system_info(self):
        """获取系统基本信息"""
        commands = {
            'system': 'cat /etc/openwrt_release',
            'uptime': 'uptime',
            'memory': 'free -m',
            'disk': 'df -h',
            'processes': 'ps aux | head -10'
        }
        
        info = {}
        for key, cmd in commands.items():
            result = self.run_ssh_command(cmd)
            info[key] = result
        
        return info
    
    def get_network_config(self):
        """获取网络配置信息"""
        commands = {
            'network_config': 'cat /etc/config/network',
            'wireless_config': 'cat /etc/config/wireless',
            'dhcp_config': 'cat /etc/config/dhcp',
            'firewall_config': 'cat /etc/config/firewall',
            'interfaces': 'ip addr show',
            'routing_table': 'ip route show',
            'wireless_status': 'iwinfo',
            'active_connections': 'netstat -tuln',
        }
        
        config = {}
        for key, cmd in commands.items():
            result = self.run_ssh_command(cmd)
            config[key] = result
        
        return config
    
    def analyze_config_with_ai(self, config_type="network"):
        """使用AI分析配置"""
        if config_type == "network":
            config_data = self.get_network_config()
        elif config_type == "system":
            config_data = self.get_system_info()
        else:
            config_data = {**self.get_system_info(), **self.get_network_config()}
        
        # 构建上下文信息
        context = f"OpenWrt设备: {self.host}:{self.port}\n"
        context += f"检查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        for key, result in config_data.items():
            if result['success']:
                context += f"=== {key.upper()} ===\n"
                context += result['stdout'] + "\n\n"
            else:
                context += f"=== {key.upper()} (ERROR) ===\n"
                context += f"错误: {result['stderr']}\n\n"
        
        # 调用AI分析
        prompt = f"请分析这个OpenWrt路由器的{config_type}配置，识别潜在问题并提供优化建议。"
        ai_result = self.call_aichat(prompt, context)
        
        return {
            'config_data': config_data,
            'ai_analysis': ai_result
        }
    
    def interactive_mode(self):
        """交互模式"""
        print(f"=== OpenWrt AI配置助手 ===")
        print(f"连接到: {self.username}@{self.host}:{self.port}")
        print("输入 'help' 查看可用命令，输入 'exit' 退出\n")
        
        while True:
            try:
                user_input = input("AI助手> ").strip()
                
                if user_input.lower() in ['exit', 'quit', 'q']:
                    print("再见!")
                    break
                elif user_input.lower() == 'help':
                    self.show_help()
                elif user_input.startswith('ssh '):
                    # 直接执行SSH命令
                    cmd = user_input[4:]
                    result = self.run_ssh_command(cmd)
                    if result['success']:
                        print(result['stdout'])
                    else:
                        print(f"错误: {result['stderr']}")
                elif user_input.startswith('analyze '):
                    # AI分析特定配置
                    config_type = user_input[8:].strip()
                    if not config_type:
                        config_type = "all"
                    print("正在分析配置...")
                    result = self.analyze_config_with_ai(config_type)
                    if result['ai_analysis']['success']:
                        print("\n=== AI分析结果 ===")
                        print(result['ai_analysis']['response'])
                    else:
                        print(f"AI分析失败: {result['ai_analysis']['error']}")
                elif user_input:
                    # 将用户输入作为问题发送给AI
                    print("正在咨询AI...")
                    # 获取当前配置作为上下文
                    current_config = self.get_network_config()
                    context = ""
                    for key, result in current_config.items():
                        if result['success'] and result['stdout'].strip():
                            context += f"=== {key} ===\n{result['stdout']}\n\n"
                    
                    ai_result = self.call_aichat(user_input, context)
                    if ai_result['success']:
                        print("\n=== AI回答 ===")
                        print(ai_result['response'])
                    else:
                        print(f"AI调用失败: {ai_result['error']}")
                        
            except KeyboardInterrupt:
                print("\n再见!")
                break
            except Exception as e:
                print(f"发生错误: {e}")
    
    def show_help(self):
        """显示帮助信息"""
        help_text = """
可用命令:
  help              - 显示此帮助信息
  ssh <命令>        - 在OpenWrt设备上执行命令
  analyze [类型]    - 使用AI分析配置 (network/system/all)
  exit/quit/q       - 退出程序
  
其他任何输入都会作为问题发送给AI助手进行回答。

示例:
  ssh uci show network
  analyze network  
  如何配置端口转发？
  检查防火墙规则是否正确
        """
        print(help_text)

def main():
    parser = argparse.ArgumentParser(description='OpenWrt AI配置检查助手')
    parser.add_argument('host', help='OpenWrt设备IP地址')
    parser.add_argument('-p', '--port', type=int, default=22, help='SSH端口 (默认: 22)')
    parser.add_argument('-u', '--username', default='root', help='用户名 (默认: root)')
    parser.add_argument('-c', '--command', help='执行单个命令后退出')
    parser.add_argument('-a', '--analyze', choices=['network', 'system', 'all'], 
                       help='分析配置后退出')
    
    args = parser.parse_args()
    
    # 检查aichat是否可用
    try:
        subprocess.run(['aichat', '--version'], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("错误: 未找到aichat命令，请确保已正确安装aichat")
        sys.exit(1)
    
    helper = OpenWrtAIHelper(args.host, args.port, args.username)
    
    # 测试SSH连接
    print(f"测试连接到 {args.username}@{args.host}:{args.port}...")
    test_result = helper.run_ssh_command('echo "连接成功"')
    if not test_result['success']:
        print(f"SSH连接失败: {test_result['stderr']}")
        sys.exit(1)
    
    if args.command:
        # 执行单个命令
        result = helper.run_ssh_command(args.command)
        if result['success']:
            print(result['stdout'])
        else:
            print(f"错误: {result['stderr']}")
    elif args.analyze:
        # 分析配置
        print(f"正在分析{args.analyze}配置...")
        result = helper.analyze_config_with_ai(args.analyze)
        if result['ai_analysis']['success']:
            print("=== AI分析结果 ===")
            print(result['ai_analysis']['response'])
        else:
            print(f"AI分析失败: {result['ai_analysis']['error']}")
    else:
        # 交互模式
        helper.interactive_mode()

if __name__ == "__main__":
    main()