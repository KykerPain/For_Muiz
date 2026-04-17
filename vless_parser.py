# -*- coding: utf-8 -*-
# vless_parser.py — разбираем ссылки вида vless://... в словарь

import base64
import urllib.parse
import json
import re

def parse_vless_url(url):
    """
    Парсит VLESS-ссылку и возвращает словарь с параметрами
    Пример: vless://uuid@host:port?security=reality&type=tcp&flow=xtls-rprx-vision&sni=...
    """
    if '#' in url:
        url, fragment = url.split('#', 1)
    else:
        fragment = ''
    
    if not url.startswith('vless://'):
        print("❌ Это не VLESS-ссылка!")
        return None
    
    url = url.replace('vless://', '')
    
    if '@' not in url:
        print("❌ Неверный формат ссылки")
        return None
    
    auth, rest = url.split('@', 1)
    uuid = auth  
    
    if '?' in rest:
        host_port, query = rest.split('?', 1)
    else:
        host_port = rest
        query = ''
    
    if ':' in host_port:
        host, port = host_port.rsplit(':', 1)
        port = int(port)
    else:
        print("❌ Не указан порт")
        return None
    
    params = urllib.parse.parse_qs(query)
    params = {k: v[0] if isinstance(v, list) else v for k, v in params.items()}
    
    config = {
        'uuid': uuid,
        'address': host,
        'port': port,
        'security': params.get('security', 'none'),
        'type': params.get('type', 'tcp'),
        'flow': params.get('flow', ''),
        'sni': params.get('sni', host),  # Если нет SNI — берём хост
        'fp': params.get('fp', 'chrome'),  # fingerprint
        'pbk': params.get('pbk', ''),  # public key для reality
        'sid': params.get('sid', ''),  # short id для reality
        'headerType': params.get('headerType', 'none'),
        'path': params.get('path', ''),
        'host_header': params.get('host', ''),  # host в заголовке (для ws/http)
        'remark': fragment  # Название из #...
    }
    
    return config


def parse_subscription_text(text):
    """
    Парсит текст подписки (может содержать несколько ссылок, в т.ч. base64)
    """
    configs = []
    try:
        decoded = base64.b64decode(text.strip()).decode('utf-8')
        lines = decoded.split('\n')
    except:
        lines = text.strip().split('\n')
    
    for line in lines:
        line = line.strip()
        if line.startswith('vless://'):
            cfg = parse_vless_url(line)
            if cfg:
                configs.append(cfg)
    
    return configs


def generate_xray_config(vless_config, local_port=1080):
    """
    Генерирует JSON-конфиг для xray-core на основе параметров VLESS
    """
    config = {
        "log": {
            "loglevel": "warning" 
        },
        "inbounds": [{
            "port": local_port,
            "listen": "127.0.0.1",
            "protocol": "socks",
            "settings": {
                "auth": "noauth",
                "udp": True
            },
            "sniffing": {
                "enabled": True,
                "destOverride": ["http", "tls"]
            }
        }],
        "outbounds": [{
            "protocol": "vless",
            "settings": {
                "vnext": [{
                    "address": vless_config['address'],
                    "port": vless_config['port'],
                    "users": [{
                        "id": vless_config['uuid'],
                        "flow": vless_config['flow'],
                        "encryption": "none" 
                    }]
                }]
            },
            "streamSettings": {
                "network": vless_config['type'],
                "security": vless_config['security']
            },
            "tag": "proxy"
        }],
        "routing": {
            "rules": [{
                "type": "field",
                "ip": ["geoip:private"],
                "outboundTag": "direct"
            }]
        }
    }
    
    if vless_config['security'] == 'reality':
        config['outbounds'][0]['streamSettings']['security'] = 'reality'
        config['outbounds'][0]['streamSettings']['realitySettings'] = {
            "show": False,
            "fingerprint": vless_config['fp'],
            "serverName": vless_config['sni'],
            "publicKey": vless_config['pbk'],
            "shortId": vless_config['sid'],
            "spiderX": ""  
        }
    
    if vless_config['type'] == 'tcp':
        config['outbounds'][0]['streamSettings']['tcpSettings'] = {
            "header": {
                "type": vless_config['headerType']
            }
        }
    
    if vless_config['type'] == 'ws':
        config['outbounds'][0]['streamSettings']['wsSettings'] = {
            "path": vless_config['path'],
            "headers": {
                "Host": vless_config['host_header']
            }
        }
    
    config['outbounds'].append({
        "protocol": "freedom",
        "tag": "direct"
    })
    
    return config