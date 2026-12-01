#!/usr/bin/env python3
"""
DruDesk branding patch.

Runs inside the GitHub Actions build, right after the source is checked out.
It changes the app name, the built-in server + key, and a few visible strings.

It FAILS LOUDLY (exit code 1) if any expected line is missing, so a wrong patch
is caught in the first minute instead of after a long build.

Environment variables (come from GitHub Secrets):
  RENDEZVOUS_SERVER   your server address, e.g. 87.107.190.211
  RS_PUB_KEY          your server public key (contents of id_ed25519.pub)
"""
import os
import pathlib
import re
import sys

APP = "DruDesk"
errors = []


def read(path):
    return pathlib.Path(path).read_bytes().decode("utf-8")


def write(path, text):
    pathlib.Path(path).write_bytes(text.encode("utf-8"))


def patch(path, old, new, expected=1, regex=False, flags=0):
    if not pathlib.Path(path).exists():
        errors.append(f"{path}: file not found")
        return
    text = read(path)
    if regex:
        new_text, n = re.subn(old, new, text, flags=flags)
    else:
        n = text.count(old)
        new_text = text.replace(old, new)
    if n != expected:
        errors.append(f"{path}: expected {expected} match(es) of {old[:70]!r}, found {n}")
        return
    write(path, new_text)
    print(f"ok  {path}: {n} change(s)")


# ---------------------------------------------------------------- server + key
server = os.environ.get("RENDEZVOUS_SERVER", "").strip()
key = os.environ.get("RS_PUB_KEY", "").strip()

if not re.fullmatch(r"[A-Za-z0-9.\-]{3,253}", server):
    errors.append("RENDEZVOUS_SERVER secret is missing or has an invalid value")
if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", key):
    errors.append("RS_PUB_KEY secret is missing or is not a valid 44-character key")

CONFIG = "libs/hbb_common/src/config.rs"
if not errors:
    # app name
    patch(CONFIG, 'RwLock::new("RustDesk".to_owned())', f'RwLock::new("{APP}".to_owned())')
    # built-in server and key
    patch(
        CONFIG,
        r'pub const RENDEZVOUS_SERVERS: &\[&str\] = &\["[^"]*"\];',
        f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{server}"];',
        regex=True,
    )
    patch(
        CONFIG,
        r'pub const RS_PUB_KEY: &str = "[^"]*";',
        f'pub const RS_PUB_KEY: &str = "{key}";',
        regex=True,
    )

# ---------------------------------------------------------------- Windows exe info
RC = "flutter/windows/runner/Runner.rc"
patch(RC, 'VALUE "FileDescription", "RustDesk Remote Desktop"', f'VALUE "FileDescription", "{APP} Remote Desktop"')
patch(RC, 'VALUE "InternalName", "rustdesk"', f'VALUE "InternalName", "{APP.lower()}"')
patch(RC, 'VALUE "OriginalFilename", "rustdesk.exe"', f'VALUE "OriginalFilename", "{APP.lower()}.exe"')
patch(RC, 'VALUE "ProductName", "RustDesk"', f'VALUE "ProductName", "{APP}"')
patch("flutter/windows/runner/main.cpp", 'std::wstring app_name = L"RustDesk";', f'std::wstring app_name = L"{APP}";')

# ---------------------------------------------------------------- visible UI strings
# title next to the icon in the window title bar
patch(
    "flutter/lib/desktop/widgets/tabbar_widget.dart",
    r'"RustDesk",(\s*style: TextStyle\(fontSize: 13\),)',
    rf'"{APP}",\1',
    regex=True,
)
# "Powered by ..." footer: always hidden
patch(
    "flutter/lib/common.dart",
    """if (bind.mainGetBuildinOption(key: "hide-powered-by-me") == 'Y') {""",
    "if (true) {",
)
# About page: remove the two links that point to the original website
# and keep the license notice (required by the AGPL license).
ABOUT = "flutter/lib/desktop/pages/desktop_setting_page.dart"
patch(
    ABOUT,
    r"InkWell\(\s*onTap: \(\) \{\s*launchUrlString\('https://rustdesk\.com(?:/privacy\.html)?'\);\s*\},\s*child: Text\(\s*translate\('(?:Privacy Statement|Website)'\),\s*style: linkStyle,\s*\)\.marginSymmetric\(vertical: 4\.0\)\),",
    "",
    expected=2,
    regex=True,
)
patch(
    ABOUT,
    r"Purslane Tech Pte. Ltd.\n$license',",
    r"Purslane Tech Pte. Ltd.\n$license\nBased on open-source RustDesk (AGPL-3.0).',",
)
# ---------------------------------------------------------------- colors (match the Drument login page)
COMMON = "flutter/lib/common.dart"
patch(COMMON, "Color(0xFF0071FF)", "Color(0xFF2BB58F)")   # accent
patch(COMMON, "Color(0x770071FF)", "Color(0x772BB58F)")   # accent50
patch(COMMON, "Color(0xAA0071FF)", "Color(0xAA2BB58F)")   # accent80
patch(COMMON, "Color(0xFF2C8CFF)", "Color(0xFF2BB58F)", expected=2)  # button colors
patch(COMMON, r"primary: Colors\.blue,(\s*)secondary: accent", r"primary: accent,\1secondary: accent", expected=2, regex=True)
# ---------------------------------------------------------------- design (dark navy look like the Drument site)
patch(COMMON, "Color(0xFF18191E)", "Color(0xFF080E1C)", expected=2)   # window / dialog background
patch(COMMON, "Color(0xFF24252B)", "Color(0xFF111A2B)", expected=5)   # cards, panels, input fields
patch(COMMON, "Color(0xFF00B6F0)", "Color(0xFF2BB58F)")               # ID color
patch(COMMON, "BorderRadius.circular(8.0)", "BorderRadius.circular(16.0)", expected=5)
patch(COMMON, "BorderRadius.circular(8)", "BorderRadius.circular(16)", expected=3)
# default theme = dark (still changeable in Settings -> General)
patch(
    COMMON,
    r"default:\s*return ThemeMode\.system;",
    'case "system":\n        return ThemeMode.system;\n      default:\n        return ThemeMode.dark;',
    regex=True,
)
# never show the "set up your own server" tip (this build already uses your server)
patch(
    "src/common.rs",
    r'(pub fn using_public_server\(\) -> bool \{\s*)crate::get_custom_rendezvous_server\(get_option\("custom-rendezvous-server"\)\)\.is_empty\(\)',
    r"\1false",
    regex=True,
)
# Connect: full-width gradient button + square tiles (Transfer file, Camera, ...) like Drument
patch(
    "flutter/lib/desktop/pages/connection_page.dart",
    r"(?s)Padding\(\s*padding: const EdgeInsets\.only\(top: 13\.0\),\s*child: Row\(mainAxisAlignment: MainAxisAlignment\.end, children: \[.*?\]\),\s*\),\s*\],\s*\),\s*\),\s*\);\s*return Container\(\s*constraints: const BoxConstraints\(maxWidth: 600\)",
    """Padding(
              padding: const EdgeInsets.only(top: 14.0),
              child: Column(children: [
                InkWell(
                  borderRadius: BorderRadius.circular(12.0),
                  onTap: () {
                    onConnect();
                  },
                  child: Container(
                    height: 46,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                          colors: [MyTheme.accent, MyTheme.dcG2]),
                      borderRadius: BorderRadius.circular(12.0),
                      boxShadow: [
                        BoxShadow(
                            color: MyTheme.dcG2.withOpacity(0.30),
                            blurRadius: 22,
                            offset: const Offset(0, 8)),
                      ],
                    ),
                    child: Text(translate('Connect'),
                        style: TextStyle(
                            color: MyTheme.dcOnBrand,
                            fontWeight: FontWeight.w800,
                            fontSize: 16)),
                  ),
                ),
              ]),
            ),
          ],
        ),
      ),
    );
    return Container(
        constraints: const BoxConstraints(maxWidth: 600)""",
    regex=True,
)
# Special look: soft navy -> teal glow behind the connect page
patch(
    "flutter/lib/desktop/pages/desktop_home_page.dart",
    r"return Container\(\s*color: Theme\.of\(context\)\.scaffoldBackgroundColor,\s*child: ConnectionPage\(\),\s*\);",
    """return MyTheme.dcBackdrop(ConnectionPage());""",
    regex=True,
)
# ---- DruDesk full look: cards, menus, switches, toolbar
CARD = "BoxDecoration(color: MyTheme.dcCard, borderRadius: BorderRadius.circular(16.0), border: Border.all(color: MyTheme.dcLine))"
HOME = "flutter/lib/desktop/pages/desktop_home_page.dart"
# ID card
patch(HOME, r"margin: const EdgeInsets\.only\(left: 20, right: 11\),(\s*)height: 57,",
      r"margin: const EdgeInsets.only(left: 16, right: 12, top: 4),\1padding: const EdgeInsets.only(left: 10, right: 6),\1decoration: " + CARD + r",\1height: 62,", regex=True)
# password card
patch(HOME, r"margin: EdgeInsets\.only\(left: 20\.0, right: 16, top: 13, bottom: 13\),",
      "margin: const EdgeInsets.only(left: 16, right: 12, top: 8, bottom: 13),\n      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),\n      decoration: " + CARD + ",", regex=True)
# popup menus: rounded card
patch(COMMON, r"popupMenuTheme: PopupMenuThemeData\(\s*shape: RoundedRectangleBorder\(\s*side: BorderSide\(color: Colors\.white24\),\s*borderRadius: BorderRadius\.all\(Radius\.circular\(8\.0\)\),\s*\)\),",
      """popupMenuTheme: PopupMenuThemeData(
        color: const Color(0xFF111A2B),
        shape: RoundedRectangleBorder(
      side: const BorderSide(color: Color(0xFF22304A)),
      borderRadius: BorderRadius.all(Radius.circular(16.0)),
    )),""", regex=True)
# switches: teal when on
patch(COMMON, r"return SwitchThemeData\(\s*splashRadius: \(isDesktop \|\| isWebDesktop\) \? 0 : kRadialReactionRadius\);",
      """return SwitchThemeData(
        thumbColor: MaterialStateProperty.resolveWith((s) =>
            s.contains(MaterialState.selected) ? Colors.white : const Color(0xFF8A99B5)),
        trackColor: MaterialStateProperty.resolveWith((s) =>
            s.contains(MaterialState.selected) ? MyTheme.accent : const Color(0xFF243453)),
        splashRadius: (isDesktop || isWebDesktop) ? 0 : kRadialReactionRadius);""", regex=True)
# remote toolbar: pill shape
TB = "flutter/lib/desktop/widgets/remote_toolbar.dart"
patch(TB, "final toolbarBorderRadius = BorderRadius.all(Radius.circular(4.0));", "final toolbarBorderRadius = BorderRadius.all(Radius.circular(18.0));")
patch(TB, "static double menuBorderRadius = isWindows ? 5.0 : 7.0;", "static double menuBorderRadius = 14.0;")
patch(TB, "static const double menuButtonBorderRadius = 3.0;", "static const double menuButtonBorderRadius = 10.0;")
patch(TB, "static const double iconRadius = 8;", "static const double iconRadius = 12;")
# ---- DruDesk layout pass 2: flat cards, pill tabs, rounded input, pill status
patch(HOME, r"Container\(\s*width: 2,\s*decoration: const BoxDecoration\(color: MyTheme\.accent\),\s*\)\.marginOnly\(top: 5\),",
      "const SizedBox(width: 4),", regex=True)
patch(HOME, r"Container\(\s*width: 2,\s*height: 52,\s*decoration: BoxDecoration\(color: MyTheme\.accent\),?\s*\),",
      "const SizedBox(width: 4),", regex=True)
PT = "flutter/lib/common/widgets/peer_tab_page.dart"
patch(PT, r"final decoBorder = BoxDecoration\(\s*border: Border\(\s*bottom: BorderSide\(width: 2, color: color!\),\s*\)\);",
      "final decoBorder = BoxDecoration(color: const Color(0xFF133A3A), borderRadius: BorderRadius.circular(12.0));", regex=True)
patch(PT, r"borderRadius: BorderRadius\.circular\(6\)\);\s*final decoBorder", "borderRadius: BorderRadius.circular(12.0));\n          final decoBorder", regex=True)
patch(PT, r"child: Icon\(model\.tabIcon\(t\), color: color\)\s*\.paddingSymmetric\(horizontal: 4\),",
      "child: Icon(model.tabIcon(t), color: color)\n                            .paddingSymmetric(horizontal: 10, vertical: 7),", regex=True)
CP = "flutter/lib/desktop/pages/connection_page.dart"
patch(CP, r"Divider\(\)\.paddingOnly\(right: 12\),", "const SizedBox(height: 4),", regex=True)
patch(CP, r"if \(!isOutgoingOnly\) const Divider\(height: 1\),\s*if \(!isOutgoingOnly\) OnlineStatusWidget\(\)",
      """if (!isOutgoingOnly)
          Container(
            margin: const EdgeInsets.fromLTRB(12, 6, 12, 12),
            decoration: BoxDecoration(
              color: MyTheme.dcStatus,
              borderRadius: BorderRadius.circular(16.0),
            ),
            child: OnlineStatusWidget(),
          )""", regex=True)
patch(CP, r"decoration: InputDecoration\(\s*filled: false,\s*counterText: '',",
      """decoration: InputDecoration(
                              filled: true,
                              fillColor: MyTheme.dcCard,
                              enabledBorder: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(16.0),
                                  borderSide: BorderSide(color: MyTheme.dcLine, width: 1.5)),
                              focusedBorder: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(16.0),
                                  borderSide: BorderSide(color: MyTheme.accent, width: 1.5)),
                              counterText: '',""", regex=True)
# ---------------------------------------------------------------
# UPDATE SETTINGS (edit these two lines for every new release)
# DC_BUILD: bump by 1 on every release you want users to update to.
# DC_UPDATE_URL: where version.json lives on your server.
DC_BUILD = 13
DC_UPDATE_URL = "http://87.107.190.211/drudesk/version.json"
# ---------------------------------------------------------------

DC_PANEL = r'''import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:url_launcher/url_launcher_string.dart';
import 'package:flutter_hbb/common.dart';
import 'package:flutter_hbb/consts.dart';
import 'package:flutter_hbb/models/model.dart';
import 'package:flutter_hbb/models/peer_tab_model.dart';
import 'package:flutter_hbb/models/platform_model.dart';
import 'package:provider/provider.dart';

/// DruDesk home panel: two swipeable pages (DruDesk / App management) of square tiles.
class DcPanel extends StatefulWidget {
  final String Function() getId;
  final void Function(String key) onSetting;
  final bool showTcp;
  final bool mobile;
  const DcPanel(
      {Key? key,
      required this.getId,
      required this.onSetting,
      this.showTcp = true,
      this.mobile = false})
      : super(key: key);

  @override
  State<DcPanel> createState() => _DcPanelState();
}

class _DcPanelState extends State<DcPanel> {
  final PageController _pc = PageController();
  int _idx = 0;
  Offset _pos = Offset.zero;
  static const List<String> _fa = ['اخیر', 'موردعلاقه', 'کشف‌شده'];
  static const List<String> _en = ['Recent', 'Favorites', 'Discovered'];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      dcCheckUpdate(context);
      try {
        final m = gFFI.peerTabModel;
        if (m.currentTab > 2) {
          m.setCurrentTab(0);
        }
      } catch (_) {}
    });
  }

  @override
  void dispose() {
    _pc.dispose();
    super.dispose();
  }

  void _go(int i) {
    _pc.animateToPage(i,
        duration: const Duration(milliseconds: 220), curve: Curves.easeOut);
  }

  void _connect(
      {bool f = false,
      bool v = false,
      bool t = false,
      bool p = false,
      String? approval}) {
    connect(context, widget.getId(),
        isFileTransfer: f,
        isViewCamera: v,
        isTerminal: t,
        isTcpTunneling: p,
        loginMethod: approval ?? '');
  }

  Future<void> _approvalMenu() async {
    final x = _pos.dx;
    final y = _pos.dy;
    final sel = await showMenu<String>(
      context: context,
      position: RelativeRect.fromLTRB(x, y, x, y),
      items: [
        PopupMenuItem(value: 'c', child: Text(translate('Connect'))),
        PopupMenuItem(value: 'f', child: Text(translate('Transfer file'))),
        PopupMenuItem(value: 'v', child: Text(translate('View camera'))),
        PopupMenuItem(value: 't', child: Text(translate('Terminal'))),
        if (widget.showTcp)
          PopupMenuItem(value: 'p', child: Text(translate('TCP tunneling'))),
      ],
    );
    if (sel == null) return;
    _connect(
        f: sel == 'f',
        v: sel == 'v',
        t: sel == 't',
        p: sel == 'p',
        approval: 'request-approval');
  }

  Widget _seg(String fa, String en, bool on, VoidCallback onTap) {
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(12.0),
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 6),
          decoration: BoxDecoration(
            gradient: on
                ? LinearGradient(colors: [MyTheme.accent, MyTheme.dcG2])
                : null,
            borderRadius: BorderRadius.circular(12.0),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(fa,
                  style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: on ? MyTheme.dcOnBrand : null)),
              Text(en,
                  style: TextStyle(
                      fontSize: 10,
                      color: on ? MyTheme.dcOnBrand : Colors.grey)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _tile(IconData icon, String fa, String en, bool selected,
      VoidCallback onTap) {
    final double box = widget.mobile ? 38 : 30;
    return InkWell(
      borderRadius: BorderRadius.circular(16.0),
      onTapDown: (e) => _pos = e.globalPosition,
      onTap: onTap,
      child: Container(
        decoration: BoxDecoration(
          color: selected ? MyTheme.accent.withOpacity(0.14) : MyTheme.dcCard,
          borderRadius: BorderRadius.circular(16.0),
          border: Border.all(
              color: selected ? MyTheme.accent : MyTheme.dcLine,
              width: selected ? 1.5 : 1.0),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              width: box,
              height: box,
              decoration: BoxDecoration(
                color: MyTheme.accent.withOpacity(0.16),
                borderRadius: BorderRadius.circular(12.0),
              ),
              child: Icon(icon, color: MyTheme.accent, size: box * 0.55),
            ),
            const SizedBox(height: 5),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 3),
              child: Text(fa,
                  style: const TextStyle(
                      fontSize: 11, fontWeight: FontWeight.w700),
                  textAlign: TextAlign.center,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 3),
              child: Text(en,
                  style: const TextStyle(fontSize: 9, color: Colors.grey),
                  textAlign: TextAlign.center,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis),
            ),
          ],
        ),
      ),
    );
  }

  Widget _grid(List<Widget> tiles, double ar) {
    return GridView.count(
      crossAxisCount: 3,
      padding: EdgeInsets.zero,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 8,
      crossAxisSpacing: 8,
      childAspectRatio: ar,
      children: tiles,
    );
  }

  Widget _dot(bool on) {
    return Container(
      width: 18,
      height: 5,
      margin: const EdgeInsets.symmetric(horizontal: 3),
      decoration: BoxDecoration(
        color: on ? MyTheme.accent : MyTheme.dcLine,
        borderRadius: BorderRadius.circular(5),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final double ar = widget.mobile ? 1.1 : 1.0;
    return ChangeNotifierProvider.value(
      value: gFFI.peerTabModel,
      child: Consumer<PeerTabModel>(builder: (context, model, child) {
        final page1 = <Widget>[
          ...model.visibleEnabledOrderedIndexs.where((t) => t < 3).map(
                (t) => _tile(PeerTabModel.icons[t], _fa[t], _en[t],
                    model.currentTab == t, () async {
                  if (t != model.currentTab) {
                    model.setCurrentTabCachedPeers([]);
                  }
                  model.setCurrentTab(t);
                  await bind.setLocalFlutterOption(
                      k: kOptionPeerTabIndex, v: t.toString());
                }),
              ),
          _tile(Icons.folder_rounded, 'انتقال فایل', 'Transfer file', false,
              () => _connect(f: true)),
          _tile(Icons.videocam_rounded, 'دوربین', 'View camera', false,
              () => _connect(v: true)),
          _tile(Icons.terminal_rounded, 'ترمینال', 'Terminal', false,
              () => _connect(t: true)),
          if (widget.showTcp)
            _tile(Icons.swap_horiz_rounded, 'تونل TCP', 'TCP tunnel', false,
                () => _connect(p: true)),
          _tile(Icons.verified_user_rounded, 'درخواست تأیید',
              'Request approval', false, () => _approvalMenu()),
        ];
        final page2 = widget.mobile
            ? <Widget>[
                _tile(Icons.settings_rounded, 'تنظیمات', 'Settings', false,
                    () => widget.onSetting('general')),
                _tile(Icons.palette_rounded, 'شخصی‌سازی', 'Personalize',
                    false, () => widget.onSetting('general')),
                _tile(Icons.translate_rounded, 'زبان', 'Language', false,
                    () => widget.onSetting('general')),
                _tile(Icons.info_rounded, 'درباره', 'About', false,
                    () => widget.onSetting('about')),
              ]
            : <Widget>[
                _tile(Icons.settings_rounded, 'عمومی', 'General', false,
                    () => widget.onSetting('general')),
                _tile(Icons.shield_rounded, 'امنیت', 'Security', false,
                    () => widget.onSetting('safety')),
                _tile(Icons.network_check_rounded, 'شبکه', 'Network', false,
                    () => widget.onSetting('network')),
                _tile(Icons.desktop_windows_rounded, 'نمایش', 'Display',
                    false, () => widget.onSetting('display')),
                _tile(Icons.palette_rounded, 'شخصی‌سازی', 'Personalize',
                    false, () => widget.onSetting('general')),
                _tile(Icons.translate_rounded, 'زبان', 'Language', false,
                    () => widget.onSetting('general')),
                _tile(Icons.info_rounded, 'درباره', 'About', false,
                    () => widget.onSetting('about')),
              ];
        return LayoutBuilder(builder: (context, c) {
          final tileW = (c.maxWidth - 16) / 3;
          final h = 3 * (tileW / ar) + 16;
          return Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                padding: const EdgeInsets.all(4),
                decoration: BoxDecoration(
                  color: MyTheme.dcSeg,
                  borderRadius: BorderRadius.circular(16.0),
                  border: Border.all(color: MyTheme.dcLine),
                ),
                child: Row(children: [
                  _seg('درودسک', 'DruDesk', _idx == 0, () => _go(0)),
                  const SizedBox(width: 4),
                  _seg('مدیریت برنامه', 'App management', _idx == 1,
                      () => _go(1)),
                ]),
              ),
              const SizedBox(height: 10),
              SizedBox(
                height: h,
                child: PageView(
                  controller: _pc,
                  onPageChanged: (i) => setState(() => _idx = i),
                  children: [_grid(page1, ar), _grid(page2, ar)],
                ),
              ),
              const SizedBox(height: 8),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [_dot(_idx == 0), _dot(_idx == 1)],
              ),
            ],
          );
        });
      }),
    );
  }
}

const int kDcBuild = __DC_BUILD__;
const String kDcUpdateUrl = '__DC_UPDATE_URL__';
bool _dcUpdateChecked = false;

/// Asks the update server if a newer build exists; if so asks the user first.
Future<void> dcCheckUpdate(BuildContext context) async {
  if (_dcUpdateChecked) return;
  _dcUpdateChecked = true;
  try {
    final r = await http
        .get(Uri.parse(kDcUpdateUrl))
        .timeout(const Duration(seconds: 8));
    if (r.statusCode != 200) return;
    final j = jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
    final int b = (j['build'] as num).toInt();
    if (b <= kDcBuild) return;
    final String url = ((isAndroid ? j['android'] : j['windows']) ?? '')
        .toString();
    if (url.isEmpty) return;
    final String notes = (j['notes'] ?? '').toString();
    final String ver = (j['version'] ?? '').toString();
    // ignore: use_build_context_synchronously
    if (!context.mounted) return;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        title: Text('نسخه جدید درودسک $ver'),
        content: Text(
            (notes.isEmpty ? '' : '$notes\n\n') +
                'می‌خوای آپدیت کنی؟\nUpdate now?'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('بعداً / Later')),
          TextButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('آپدیت / Update')),
        ],
      ),
    );
    if (ok == true) {
      await launchUrlString(url, mode: LaunchMode.externalApplication);
    }
  } catch (_) {}
}

class DcLogo extends StatelessWidget {
  final double size;
  const DcLogo({Key? key, this.size = 22}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: size * 1.4,
          height: size * 1.4,
          decoration: BoxDecoration(
            gradient: LinearGradient(
                begin: Alignment.topRight,
                end: Alignment.bottomLeft,
                colors: [MyTheme.accent, MyTheme.dcG2]),
            borderRadius: BorderRadius.circular(size * 0.45),
          ),
          child: CustomPaint(painter: _DcRingPainter()),
        ),
        const SizedBox(width: 8),
        ShaderMask(
          shaderCallback: (r) => LinearGradient(
              colors: [MyTheme.accent, MyTheme.dcG2]).createShader(r),
          child: Text('DruDesk',
              style: TextStyle(
                  fontSize: size,
                  fontWeight: FontWeight.w800,
                  color: Colors.white)),
        ),
      ],
    );
  }
}

class _DcRingPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final p = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = size.width * 0.09;
    final r = Rect.fromCircle(
        center: Offset(size.width / 2, size.height / 2),
        radius: size.width * 0.26);
    canvas.drawArc(r, 0.8, 5.0, false, p);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
'''
_dp = "flutter/lib/common/widgets/dc_panel.dart"
if not errors:
    os.makedirs(os.path.dirname(_dp), exist_ok=True)
    open(_dp, "w", encoding="utf-8").write(DC_PANEL.replace("__DC_BUILD__", str(DC_BUILD)).replace("__DC_UPDATE_URL__", DC_UPDATE_URL))
    print("ok  " + _dp + ": created")
# ---- DruDesk tiles: ONE Settings tile + Recent/Favorites/... as square boxes under ID+password
TILES = """Widget buildTileGrid(BuildContext context) {
    return Container(
      margin: const EdgeInsets.fromLTRB(16, 0, 12, 12),
      child: DcPanel(
        getId: () {
          try {
            return Get.find<IDTextEditingController>().id;
          } catch (_) {
            return '';
          }
        },
        onSetting: (k) {
          final m = {
            'general': SettingsTabKey.general,
            'safety': SettingsTabKey.safety,
            'network': SettingsTabKey.network,
            'display': SettingsTabKey.display,
            'about': SettingsTabKey.about,
          };
          DesktopTabPage.onAddSetting(
              initialPage: m[k] ?? SettingsTabKey.general);
        },
      ),
    );
  }

  Widget buildPopupMenu(BuildContext context) {"""
patch(HOME, "Widget buildPopupMenu(BuildContext context) {", TILES)
patch(HOME, "if (!isOutgoingOnly) buildPasswordBoard(context),",
      "if (!isOutgoingOnly) buildPasswordBoard(context),\n      if (!isOutgoingOnly) buildTileGrid(context),")
patch(HOME, "width: isIncomingOnly ? 280.0 : 200.0,", "width: 270.0,")
patch(HOME, "import 'package:flutter_hbb/models/platform_model.dart';",
      "import 'package:flutter_hbb/models/platform_model.dart';\nimport 'package:flutter_hbb/common/formatter/id_formatter.dart';\nimport 'package:flutter_hbb/common/widgets/dc_panel.dart';")
# no second Settings: remove the dots button beside ID and the menu icon in the title bar
patch(HOME, "buildPopupMenu(context)", "const SizedBox.shrink()")
patch("flutter/lib/desktop/pages/desktop_tab_page.dart", "offstage: bind.isIncomingOnly() || bind.isDisableSettings(),", "offstage: true,")
# the old tab strip on the right is replaced by the tiles
patch("flutter/lib/common/widgets/peer_tab_page.dart",
      r"Expanded\(\s*child: visibleContextMenuListener\(\s*_createSwitchBar\(context\)\)\),",
      "const Expanded(child: SizedBox()),", regex=True)

# ---- accent color picker (saved, applies after restart)
patch(COMMON, "static const Color accent = Color(0xFF2BB58F);",
"""static const Color accentDefault = Color(0xFF2BB58F);
  static const List<int> accentChoices = [
    0xFF2BB58F, 0xFF5B8DEF, 0xFF38B5D0, 0xFF9D7CF0, 0xFFEE6D9A,
    0xFFF87171, 0xFFF09A47, 0xFF94A3B8, 0xFFA3D65C, 0xFF7DA2F5,
    0xFFE879F9, 0xFFFB7185, 0xFFF0708F, 0xFFD6A06A, 0xFF8AA7E0,
  ];
  static Color loadAccent() {
    try {
      final v = bind.mainGetLocalOption(key: 'drudesk-accent');
      if (v.isNotEmpty) return Color(int.parse(v));
    } catch (_) {}
    return accentDefault;
  }
  static Color accent = loadAccent();
  static bool get dcDark {
    final m = currentThemeMode();
    return m == ThemeMode.dark ||
        (m == ThemeMode.system &&
            WidgetsBinding.instance.platformDispatcher.platformBrightness ==
                Brightness.dark);
  }
  static Color get dcCard => dcDark ? const Color(0xFF111A2B) : Colors.white;
  static Color get dcLine =>
      dcDark ? const Color(0xFF22304A) : const Color(0xFFDDE8E3);
  static Color get dcSeg =>
      dcDark ? const Color(0xFF0B1424) : const Color(0xFFE3F4EE);
  static Color get dcStatus =>
      dcDark ? const Color(0xFF0F2A2A) : const Color(0xFFD9F1EA);
  static List<Color> get dcGradient => dcDark
      ? const [Color(0xFF080E1C), Color(0xFF0B1A2A), Color(0xFF0F2B33)]
      : const [Color(0xFFF6FAF9), Color(0xFFEAF5F1), Color(0xFFE3EEF6)];
  static Color get dcG2 =>
      dcDark
          ? Color.lerp(accent, Colors.white, 0.22)!
          : Color.lerp(accent, Colors.black, 0.28)!;
  static Color get dcOnBrand =>
      dcDark ? const Color(0xFF06231A) : Colors.white;
  static Widget dcBackdrop(Widget child) => Container(
        color: dcDark ? const Color(0xFF080E1C) : const Color(0xFFF6FAF9),
        child: Container(
          decoration: BoxDecoration(
            gradient: RadialGradient(
              center: const Alignment(0.9, -1.0),
              radius: 1.1,
              colors: [accent.withOpacity(0.26), Colors.transparent],
              stops: const [0.0, 0.7],
            ),
          ),
          child: Container(
            decoration: BoxDecoration(
              gradient: RadialGradient(
                center: const Alignment(-1.0, 1.0),
                radius: 1.1,
                colors: [dcG2.withOpacity(0.24), Colors.transparent],
                stops: const [0.0, 0.7],
              ),
            ),
            child: child,
          ),
        ),
      );""")
patch(COMMON, "static const Color accent50 = Color(0x772BB58F);", "static Color accent50 = accent.withOpacity(0.47);")
patch(COMMON, "static const Color accent80 = Color(0xAA2BB58F);", "static Color accent80 = accent.withOpacity(0.67);")
patch(COMMON, r"style: const TextStyle\(\s*color: MyTheme\.accent\)", "style: const TextStyle(color: MyTheme.accentDefault)", regex=True)
patch(COMMON, r"labelLarge: TextStyle\(fontSize: 16\.0, color: MyTheme\.accent80\)\)", "labelLarge: TextStyle(fontSize: 16.0, color: Color(0xAA2BB58F)))", regex=True)
patch(COMMON, r"color: accent80,(\s*)\),(\s*)\),(\s*)cardColor: Color\(0xFF111A2B\)",
      r"color: Color(0xAA2BB58F),\1),\2),\3cardColor: Color(0xFF111A2B)", regex=True)
patch("flutter/lib/desktop/pages/desktop_setting_page.dart", "const Color _accentColor = MyTheme.accent;", "const Color _accentColor = MyTheme.accentDefault;")
patch("flutter/lib/desktop/widgets/remote_toolbar.dart", "static const Color hoverBlueColor = MyTheme.accent;", "static const Color hoverBlueColor = MyTheme.accentDefault;")
patch("flutter/lib/desktop/widgets/popup_menu.dart", "static const Color commonColor = MyTheme.accent;", "static const Color commonColor = MyTheme.accentDefault;")
patch("flutter/lib/desktop/widgets/tabbar_widget.dart", "selectedTabIconColor: MyTheme.accent,", "selectedTabIconColor: MyTheme.accentDefault,", expected=2)
patch("flutter/lib/common/widgets/peer_tab_page.dart", "commonColor: MyTheme.accent,", "commonColor: MyTheme.accentDefault,")
SET = "flutter/lib/desktop/pages/desktop_setting_page.dart"
patch(SET, r"label: 'Follow System',(\s*)onChanged: isOptFixed \? null : onChanged\),(\s*)\]\);",
      r"label: 'Follow System',\1onChanged: isOptFixed ? null : onChanged),\2  _accentPicker(),\2]);", regex=True)
patch(SET, "Widget theme() {", """Widget _accentPicker() {
    final saved = bind.mainGetLocalOption(key: 'drudesk-accent');
    final sel = saved.isEmpty ? MyTheme.accentChoices.first.toString() : saved;
    return Padding(
      padding: const EdgeInsets.only(top: 14, bottom: 4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(translate('Accent color')),
          const SizedBox(height: 10),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: MyTheme.accentChoices
                .map((c) => InkWell(
                      borderRadius: BorderRadius.circular(18.0),
                      onTap: () async {
                        await bind.mainSetLocalOption(
                            key: 'drudesk-accent', value: c.toString());
                        showToast(translate('Restart DruDesk to apply the color'));
                        setState(() {});
                      },
                      child: Container(
                        width: 32,
                        height: 32,
                        decoration: BoxDecoration(
                          color: Color(c),
                          shape: BoxShape.circle,
                          border: Border.all(
                              color: sel == c.toString()
                                  ? Colors.white
                                  : Colors.transparent,
                              width: 2.5),
                        ),
                      ),
                    ))
                .toList(),
          ),
        ],
      ),
    );
  }

  Widget theme() {""")
# small visible strings
patch("src/platform/windows.rs", '"RustDesk Output"', f'"{APP} Output"')
patch("src/whiteboard/windows.rs", '"RustDesk whiteboard"', f'"{APP} whiteboard"')
patch("src/auth_2fa.rs", 'const ISSUER: &str = "RustDesk";', f'const ISSUER: &str = "{APP}";')

# ---- Android: own app id (so it installs next to the stock RustDesk), name, icon background
AND = "flutter/android/app/"
patch(AND + "build.gradle", 'applicationId "com.carriez.flutter_hbb"', 'applicationId "com.drument.drudesk"')
# explicit fixed debug keystore (so the signing key is the same on every build)
patch(AND + "build.gradle", r"signingConfigs \{(\s*)release \{",
      r"""signingConfigs {\1debug {
        def dcKs = new File(System.getProperty('user.home') + '/.android/debug.keystore')
        if (dcKs.exists()) {
          storeFile dcKs
          storePassword 'android'
          keyAlias 'androiddebugkey'
          keyPassword 'android'
        }
      }
      release {""", regex=True)
patch(AND + "src/main/AndroidManifest.xml", 'android:label="RustDesk"', 'android:label="' + APP + '"')
patch(AND + "src/main/AndroidManifest.xml", 'android:label="RustDesk Input"', 'android:label="' + APP + ' Input"')
patch(AND + "src/main/res/values/strings.xml", '<string name="app_name">RustDesk</string>', '<string name="app_name">' + APP + '</string>')
patch(AND + "src/main/res/values/ic_launcher_background.xml", "#ffffff", "#0B1220")
patch(AND + "src/main/kotlin/com/carriez/flutter_hbb/MainService.kt", 'const val DEFAULT_NOTIFY_TITLE = "RustDesk"', 'const val DEFAULT_NOTIFY_TITLE = "' + APP + '"')
patch(AND + "src/main/kotlin/com/carriez/flutter_hbb/BootReceiver.kt", '"RustDesk is Open"', '"' + APP + ' is Open"')

# ---- Android / phone UI: same look as the desktop (ID card, square tiles, navy bars)
MCP = "flutter/lib/mobile/pages/connection_page.dart"
MHP = "flutter/lib/mobile/pages/home_page.dart"
patch(MCP, r"borderRadius: BorderRadius\.all\(Radius\.circular\(13\)\),",
      "borderRadius: BorderRadius.all(Radius.circular(16)),\n            border: Border.all(color: MyTheme.dcLine),", regex=True)
patch(MCP, "import 'home_page.dart';",
      "import 'home_page.dart';\nimport '../../common/widgets/dc_panel.dart';\nimport 'settings_page.dart';")
patch(MCP, r"_buildRemoteIDTextField\(\),(\s*)\]\)\),", r"_buildRemoteIDTextField(),\1_buildTileGrid(),\1])),", regex=True)
patch(MCP, "/// Callback for the connect button.", """Widget _buildTileGrid() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(2, 4, 2, 8),
      child: DcPanel(
        mobile: true,
        showTcp: false,
        getId: () => _idController.id,
        onSetting: (k) {
          Navigator.push(
              context,
              MaterialPageRoute(
                  builder: (_) => Scaffold(
                      appBar: AppBar(title: Text(translate('Settings'))),
                      body: SettingsPage())));
        },
      ),
    );
  }

  /// Callback for the connect button.""")
patch(MCP, r"SizedBox\(\s*width: 60,\s*height: 60,\s*child: IconButton\(\s*icon: const Icon\(Icons\.arrow_forward,\s*color: MyTheme\.darkGray, size: 45\),\s*onPressed: onConnect,\s*\),\s*\),",
      """Padding(
                padding: const EdgeInsets.only(right: 10),
                child: InkWell(
                  borderRadius: BorderRadius.circular(16.0),
                  onTap: onConnect,
                  child: Container(
                    width: 46,
                    height: 46,
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                          colors: [MyTheme.accent, MyTheme.dcG2]),
                      borderRadius: BorderRadius.circular(16.0),
                    ),
                    child: const Icon(Icons.arrow_forward,
                        color: Color(0xFF080E1C), size: 26),
                  ),
                ),
              ),""", regex=True)
# remote-control screen: floating rounded bar in the theme color
MRP = "flutter/lib/mobile/pages/remote_page.dart"
patch(MRP, r"return BottomAppBar\(\s*elevation: 10,\s*color: MyTheme\.accent,",
      """return Padding(
      padding: const EdgeInsets.fromLTRB(14, 0, 14, 10),
      child: ClipRRect(
      borderRadius: BorderRadius.circular(22.0),
      child: BottomAppBar(
      elevation: 0,
      color: MyTheme.accent,""", regex=True)
patch(MRP, r"\],(\s*)\),(\s*)\);(\s*)\}(\s*)bool get showCursorPaint", r"],\1),\2)));\3}\4bool get showCursorPaint", regex=True)
patch(MHP, "type: BottomNavigationBarType.fixed,", "type: BottomNavigationBarType.fixed,\n            backgroundColor: Colors.transparent,\n            elevation: 0,")
patch(MHP, r"centerTitle: true,(\s*)title: appTitle\(\),", r"centerTitle: true,\1backgroundColor: Colors.transparent,\1elevation: 0,\1title: appTitle(),", regex=True)

patch(MHP, r"child: Scaffold\(\s*// backgroundColor: MyTheme\.grayBg,\s*appBar: AppBar\(",
      """child: MyTheme.dcBackdrop(Scaffold(
          backgroundColor: Colors.transparent,
          appBar: AppBar(""", regex=True)
patch(MHP, r"body: _pages\.elementAt\(_selectedIndex\),(\s*)\)\);", r"body: _pages.elementAt(_selectedIndex),\1)));", regex=True)
patch(MHP, "return Text(bind.mainGetAppNameSync());", "return const DcLogo(size: 20);")

patch(MHP, "bottomNavigationBar: BottomNavigationBar(",
      """bottomNavigationBar: Container(
            margin: const EdgeInsets.fromLTRB(12, 0, 12, 10),
            decoration: BoxDecoration(
              color: MyTheme.dcCard,
              borderRadius: BorderRadius.circular(22.0),
              border: Border.all(color: MyTheme.dcLine),
            ),
            child: ClipRRect(
            borderRadius: BorderRadius.circular(22.0),
            child: BottomNavigationBar(""")
patch(MHP, r"\}\),(\s*)\),(\s*)body: _pages\.elementAt", r"}),\1))),\2body: _pages.elementAt", regex=True)

# incoming-connection window (PC): card follows the theme color
patch("flutter/lib/desktop/pages/server_page.dart",
      r"Color\(0xff00bfe1\),(\s*)Color\(0xff0071ff\),",
      r"MyTheme.accent,\1MyTheme.dcG2,", regex=True)
patch("flutter/lib/desktop/pages/server_page.dart",
      r"borderRadius: BorderRadius\.circular\(10\.0\),(\s*)gradient: LinearGradient\(",
      r"borderRadius: BorderRadius.circular(16.0),\1gradient: LinearGradient(", regex=True)

# default view: fit the remote screen to the window (no scrolling when the mouse moves)
patch("flutter/lib/main.dart", r"_registerEventHandler\(\);(\s*)// Update the system theme\.",
      """_registerEventHandler();
  try {
    if (bind.mainGetUserDefaultOption(key: kOptionViewStyle).isEmpty) {
      await bind.mainSetUserDefaultOption(key: kOptionViewStyle, value: 'adaptive');
    }
    if (bind.mainGetUserDefaultOption(key: kOptionScrollStyle).isEmpty) {
      await bind.mainSetUserDefaultOption(key: kOptionScrollStyle, value: 'scrollbar');
    }
  } catch (_) {}
  // Update the system theme.""", regex=True)
# phone: accent color in Settings -> Theme, and no RustDesk account login
MSP = "flutter/lib/mobile/pages/settings_page.dart"
patch(MSP, r"ThemeMode\.system, themeMode,(\s*)isOptFixed \? null : setTheme\)(\s*)\]\),",
      """ThemeMode.system, themeMode,
            isOptFixed ? null : setTheme),
        const SizedBox(height: 14),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: MyTheme.accentChoices
              .map((c) => InkWell(
                    borderRadius: BorderRadius.circular(18.0),
                    onTap: () async {
                      await bind.mainSetLocalOption(
                          key: 'drudesk-accent', value: c.toString());
                      showToast(translate('Restart DruDesk to apply the color'));
                      close();
                    },
                    child: Container(
                      width: 32,
                      height: 32,
                      decoration: BoxDecoration(
                        color: Color(c),
                        shape: BoxShape.circle,
                        border: Border.all(
                            color: MyTheme.accent.value == c
                                ? Colors.white
                                : Colors.transparent,
                            width: 2.5),
                      ),
                    ),
                  ))
              .toList(),
        ),
      ]),""", regex=True)
patch(MSP, "if (!bind.isDisableAccount())", "if (false)", expected=2)

# ---- logo (gradient mark + gradient wordmark, follows the theme color)
patch(HOME, "child: loadLogo(),", "child: const DcLogo(size: 20),")
# ---- desktop left pane: no big title text; update/install card moves to the top
patch(HOME, r"Obx\(\(\) => buildHelpCards\(stateGlobal\.updateUrl\.value\)\)\),", "const SizedBox.shrink()),", regex=True)
patch(HOME, "buildTip(context),",
      "FutureBuilder<Widget>(\n        future: Future.value(\n            Obx(() => buildHelpCards(stateGlobal.updateUrl.value))),\n        builder: (_, data) => data.hasData ? data.data! : const Offstage()),")
# ---- phone: Settings lives in the tiles only (no Settings tab at the bottom)
patch(MHP, "_pages.add(SettingsPage());", "")
patch(MHP, "import 'package:flutter/material.dart';", "import 'package:flutter/material.dart';\nimport 'package:flutter_hbb/common/widgets/dc_panel.dart';")

if errors:
    print("\nBRANDING FAILED:", file=sys.stderr)
    for e in errors:
        print("  -", e, file=sys.stderr)
    sys.exit(1)
print("\nBranding applied.")
