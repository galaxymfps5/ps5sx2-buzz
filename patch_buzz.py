import pathlib

# 1. Patch main-boot.cpp to add atomic web button bitmasks for Players 1-4
mb_path = pathlib.Path("ps5/coreorbis/main-boot.cpp")
mb = mb_path.read_text()

atomic_decl = """#include <atomic>
extern "C" std::atomic<uint32_t> g_web_buzz_buttons[4];
std::atomic<uint32_t> g_web_buzz_buttons[4] = {};
"""

if "g_web_buzz_buttons" not in mb:
    mb = atomic_decl + mb

target_apply = "static void orbis_pad_apply(OrbisPadPort &p, const OrbisPadData &d)\n{"
inject_apply = """static void orbis_pad_apply(OrbisPadPort &p, const OrbisPadData &d_in)
{
  OrbisPadData d = d_in;
  if (p.port < 4) {
    uint32_t wb = g_web_buzz_buttons[p.port].load(std::memory_order_relaxed);
    if (wb != 0) d.buttons |= wb;
  }"""

assert target_apply in mb, "Could not find orbis_pad_apply"
mb = mb.replace(target_apply, inject_apply, 1)

# Also force extra pads (P2-P4) to read as connected if web buttons are held
target_conn = "static bool orbis_pad_connected(const OrbisPadData &d)\n{\n  return d.rest[76 - 12] != 0;\n}"
inject_conn = """static bool orbis_pad_connected(const OrbisPadData &d)
{
  return d.rest[76 - 12] != 0 || d.buttons != 0;
}"""
assert target_conn in mb, "Could not find orbis_pad_connected"
mb = mb.replace(target_conn, inject_conn, 1)
mb_path.write_text(mb)

# 2. Patch fe_web.cpp to serve /buzz UI and /api/buzz input endpoint
fw_path = pathlib.Path("ps5/frontend/fe_web.cpp")
fw = fw_path.read_text()

buzz_html = r'''R"BUZZ(<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Buzz! PS5 Controller</title>
<style>
*{box-sizing:border-box;user-select:none;-webkit-user-select:none;touch-action:manipulation}
body{margin:0;padding:12px;background:#111318;color:#fff;font-family:system-ui,sans-serif;display:flex;flex-direction:column;height:100dvh;gap:10px}
.top{display:flex;gap:8px}
.pbtn{flex:1;padding:12px 0;border:2px solid #2c313d;border-radius:10px;background:#1c2029;color:#9aa3b2;font-weight:800;font-size:16px}
.pbtn.act{border-color:#ef4444;background:#2b181d;color:#fff}
.buzz{flex:2.3;border-radius:24px;border:none;background:radial-gradient(circle at 35% 30%,#ff5e5e,#b91c1c);box-shadow:0 8px 0 #7f1d1d;color:#fff;font-size:34px;font-weight:900;letter-spacing:2px}
.buzz:active,.opt:active{transform:translateY(5px);box-shadow:0 2px 0 #000}
.opts{flex:3;display:flex;flex-direction:column;gap:10px}
.opt{flex:1;border-radius:16px;border:none;font-size:22px;font-weight:800;color:#fff;box-shadow:0 6px 0 rgba(0,0,0,.45)}
.blue{background:#2563eb}.orange{background:#ea580c}.green{background:#16a34a}.yellow{background:#eab308;color:#111}
.nav{display:flex;gap:8px}
.nbtn{flex:1;padding:10px;border-radius:8px;border:1px solid #2c313d;background:#1c2029;color:#cbd5e1;font-weight:700}
</style>
</head>
<body>
<div class="top">
  <button class="pbtn act" onclick="sp(0,this)">P1</button>
  <button class="pbtn" onclick="sp(1,this)">P2</button>
  <button class="pbtn" onclick="sp(2,this)">P3</button>
  <button class="pbtn" onclick="sp(3,this)">P4</button>
</div>
<button class="buzz" data-b="BUZZ">BUZZ!</button>
<div class="opts">
  <button class="opt blue" data-b="BLUE">BLUE</button>
  <button class="opt orange" data-b="ORANGE">ORANGE</button>
  <button class="opt green" data-b="GREEN">GREEN</button>
  <button class="opt yellow" data-b="YELLOW">YELLOW</button>
</div>
<div class="nav">
  <button class="nbtn" data-b="UP">UP</button>
  <button class="nbtn" data-b="DOWN">DOWN</button>
  <button class="nbtn" data-b="START">START / OK</button>
</div>
<script>
let p=0;
function sp(n,el){p=n;document.querySelectorAll('.pbtn').forEach(b=>b.classList.remove('act'));el.classList.add('act');}
function send(b,s){
  if(s&&navigator.vibrate)navigator.vibrate(35);
  fetch('/api/buzz?p='+p+'&b='+b+'&s='+s,{keepalive:true}).catch(()=>{});
}
document.querySelectorAll('[data-b]').forEach(el=>{
  const b=el.dataset.b;
  el.addEventListener('pointerdown',e=>{e.preventDefault();send(b,1);});
  el.addEventListener('pointerup',e=>{e.preventDefault();send(b,0);});
  el.addEventListener('pointercancel',e=>{e.preventDefault();send(b,0);});
});
</script>
</body>
</html>)BUZZ"'''

web_decl = f"""#include <atomic>
extern "C" std::atomic<uint32_t> g_web_buzz_buttons[4];
namespace {{
static const char* kBuzzHtml = {buzz_html};
static uint32_t BuzzMask(const std::string& b) {{
    // Orbis ScePad bitmasks: Circle=0x2000, Cross=0x4000, Square=0x8000, Triangle=0x1000, L1=0x400, R1=0x800, Up=0x10, Down=0x40, Options=0x8
    if (b == "BUZZ")   return 0x2000u | 0x0800u; // Circle + R1
    if (b == "BLUE")   return 0x4000u | 0x0010u; // Cross + D-pad Up
    if (b == "ORANGE") return 0x8000u | 0x0020u; // Square + D-pad Right
    if (b == "GREEN")  return 0x1000u | 0x0040u; // Triangle + D-pad Down
    if (b == "YELLOW") return 0x0400u | 0x0080u; // L1 + D-pad Left
    if (b == "UP")     return 0x0010u;
    if (b == "DOWN")   return 0x0040u;
    if (b == "START")  return 0x0008u | 0x4000u;
    return 0;
}}
}}
"""

if "kBuzzHtml" not in fw:
    fw = web_decl + fw

target_route = 'else if (req.path == "/api/note" && req.method == "POST")'
inject_route = """else if (req.path == "/buzz" && req.method == "GET")
        {
                res.content_type = "text/html; charset=utf-8";
                res.body = kBuzzHtml;
        }
        else if (req.path == "/api/buzz" && req.method == "GET")
        {
                int p = std::atoi(QueryValue(req.query, "p").c_str());
                std::string b = QueryValue(req.query, "b");
                int s = std::atoi(QueryValue(req.query, "s").c_str());
                if (p >= 0 && p < 4) {
                        uint32_t m = BuzzMask(b);
                        if (s) g_web_buzz_buttons[p].fetch_or(m, std::memory_order_relaxed);
                        else   g_web_buzz_buttons[p].fetch_and(~m, std::memory_order_relaxed);
                }
                res.body = "{\\"ok\\":true}";
        }
        else if (req.path == "/api/note" && req.method == "POST")"""

assert target_route in fw, "Could not find /api/note route"
fw = fw.replace(target_route, inject_route, 1)
fw_path.write_text(fw)
print("PATCH SUCCESSFUL!")
