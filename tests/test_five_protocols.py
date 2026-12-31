"""订阅五协议回归：SOCKS5 入站保留生成，但不进订阅/短链/Clash。"""
import json, sys, tempfile, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import laobing_features as lb
import laobing_singbox as sg

class FiveProtocolTests(unittest.TestCase):
    def test_socks_inbound_kept_not_in_subscription(self):
        s = sg.default_settings("203.0.113.10")
        cfg = sg.build_config(s)
        self.assertIn("in-socks", [i["tag"] for i in cfg["inbounds"]])
        links = sg.share_links(s)
        self.assertEqual(sorted(links), ["anytls","hy2","tuic","vless","vmess"])
        self.assertNotIn("socks://", "\n".join(links.values()))
        self.assertNotIn("socks5", sg.clash_yaml(s))
        self.assertNotIn("SOCKS5", sg.clash_yaml(s))
        home = [o for o in cfg["outbounds"] if o["tag"]=="home"][0]
        self.assertEqual((home["server"], home["server_port"]), ("127.0.0.1", 8500))

    def test_hy2_brutal_bandwidth_both_ends(self):
        # Brutal 须服务端入站与客户端链接同时声明带宽，缺一端回落 BBR
        s = sg.default_settings("203.0.113.10")
        cfg = sg.build_config(s)
        hy2 = [i for i in cfg["inbounds"] if i["type"] == "hysteria2"][0]
        # 入站方向以服务器为准：up=服务器发送=客户端下载
        self.assertEqual(hy2["up_mbps"], sg.HY2_DOWN_MBPS)
        self.assertEqual(hy2["down_mbps"], sg.HY2_UP_MBPS)
        link = sg.share_links(s)["hy2"]
        self.assertIn(f"upmbps={sg.HY2_UP_MBPS}", link)
        self.assertIn(f"downmbps={sg.HY2_DOWN_MBPS}", link)
        clash = sg.clash_yaml(s)
        self.assertIn(f'up: "{sg.HY2_UP_MBPS} Mbps"', clash)
        self.assertIn(f'down: "{sg.HY2_DOWN_MBPS} Mbps"', clash)

    def test_node_alias_matches_exit_ip_location(self):
        # 别名对应实际出口 IP 所在地：家宽看住宅出口，直连看服务器 IP
        s = sg.default_settings("203.0.113.10")
        s["exit_locations"] = {
            "home": {"country": "日本", "region": "奈良县",
                     "city": "奈良", "country_code": "JP"},
            "direct": {"country": "美国", "region": "加利福尼亚州",
                       "city": "圣何塞", "country_code": "US"},
        }
        self.assertEqual(sg.node_name("vless", s),
                         "🇯🇵 日本·奈良 | VLESS Reality | 家宽")
        self.assertEqual(sg.node_name("hy2", s),
                         "🇺🇸 美国·圣何塞 | Hysteria2 | 直连极速")
        links = sg.share_links(s)
        self.assertIn("%E6%97%A5%E6%9C%AC", links["vless"])  # 日本已 URL 编码
        clash = sg.clash_yaml(s)
        self.assertIn("🇯🇵 日本·奈良 | VLESS Reality | 家宽", clash)
        self.assertIn("🇺🇸 美国·圣何塞 | Hysteria2 | 直连极速", clash)

    def test_node_alias_fallback_when_location_unknown(self):
        # 所在地未检测出来时回退品牌名，不编造位置
        s = sg.default_settings("203.0.113.10")
        self.assertEqual(sg.node_name("vless", s),
                         "云上老兵 | VLESS Reality | 家宽")
        s["exit_locations"] = {"home": {}, "direct": {"country_code": "JP"}}
        self.assertEqual(sg.node_name("hy2", s),
                         "云上老兵 | Hysteria2 | 直连极速")

    def test_exit_locations_injected_from_current_exit(self):
        with tempfile.TemporaryDirectory() as td:
            data = Path(td)
            (data / "server_info.json").write_text(json.dumps({
                "ip": "203.0.113.10", "country": "美国",
                "country_code": "US", "region": "加利福尼亚州",
                "city": "圣何塞", "checked_at": int(time.time())}))
            nodes = [{"id": "n1", "country": "日本",
                      "country_short": "JP",
                      "location": "Japan · Nara · Nara-shi"}]
            state = {"active_openvpn_node_id": "n1", "proxy_ok": True,
                     "proxy_ip": "198.51.100.7",
                     "exit_ip_info": {"location": "Japan · Nara · Nara-shi",
                                      "geo_country_short": "JP"}}
            s = lb.settings_with_exit_locations(
                data, nodes, state, sg.default_settings("203.0.113.10"))
            self.assertEqual(sg.node_name("vless", s),
                             "🇯🇵 日本·Nara-shi | VLESS Reality | 家宽")
            self.assertEqual(sg.node_name("hy2", s),
                             "🇺🇸 美国·圣何塞 | Hysteria2 | 直连极速")
            # 隧道未连接：家宽别名不冒充位置
            s2 = lb.settings_with_exit_locations(
                data, nodes, {"active_openvpn_node_id": "n1"},
                sg.default_settings("203.0.113.10"))
            self.assertEqual(sg.node_name("vless", s2),
                             "云上老兵 | VLESS Reality | 家宽")

if __name__ == "__main__":
    unittest.main()
