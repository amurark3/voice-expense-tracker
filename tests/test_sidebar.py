"""The drawer overlays the current page and uses exactly one history step."""
from tests.test_page import html
from tests.test_page_parts import run


def test_phone_actions_and_sidebar_order():
    page = html()
    nav = page.split('<nav id="menu"')[1].split('</nav>')[0]
    order = ['menu-goals', 'menu-chat', 'goals_spending', 'menu-week', 'menu-month',
             'goals_add', 'menu-bill', 'open-statement', 'open-add', 'open-income', 'menu-language']
    assert [nav.index(key) for key in order] == sorted(nav.index(key) for key in order)
    dock = page.split('id="dock"')[1].split('<main')[0]
    assert all(key in dock for key in ('open-typed', 'id="mic"', 'open-bill'))
    assert 'open-statement' not in dock and 'open-add' not in dock


def test_drawer_closes_and_restores_focus(tmp_path):
    assert run(tmp_path, "drawer.js", {"dom.js": """
      const nodes = {};
      export const byId = id => nodes[id] ??= {id, on:{}, dataset:{}, addEventListener(k,f){this.on[k]=f},
        setAttribute(k,v){this[k]=v}, removeAttribute(k){delete this[k]}, focus(){document.activeElement=this},
        querySelectorAll(){return [byId('first'),byId('last')]}, contains(){return true}};
    """}, """
      const {byId} = await import('./dom.js');
      const wide = {matches:false, addEventListener(k,f){this.resize=f}};
      globalThis.window = {matchMedia:()=>wide,addEventListener(k,f){this[k]=f}};
      globalThis.document = {body:{dataset:{}},activeElement:null};
      const steps = [];
      globalThis.history = {state:null,pushState(s){steps.push(this.state);this.state=s},
        back(){window.popstate({state:this.state=steps.pop(),stopImmediatePropagation(){}})}};
      const choose = part.drawer();
      const nav = byId('menu'), open = byId('menu-toggle');
      const log = [];
      function note(){log.push([nav.inert,byId('views').inert,document.activeElement.id,steps.length])}
      open.on.click(); note();
      const key = (key,shiftKey=false)=>nav.on.keydown({key,shiftKey,preventDefault(){}});
      key('Tab',true); note(); key('Tab'); note(); key('Escape'); note();
      open.on.click(); history.back(); note();
      open.on.click(); byId('menu-shade').on.click(); note();
      open.on.click(); nav.on.touchstart({touches:[{clientX:120,clientY:30}]});
      nav.on.touchend({changedTouches:[{clientX:20,clientY:32}]}); note();
      open.on.click(); choose(()=>log.push("chosen")); note();
      wide.matches=true; wide.resize(); note(); choose(()=>log.push("desk"));
      report(log);
    """) == [[False, True, 'first', 1], [False, True, 'last', 1], [False, True, 'first', 1],
             *[[True, False, 'menu-toggle', 0]] * 4, 'chosen', [True, False, 'menu-toggle', 0],
             [False, False, 'menu-toggle', 0], 'desk']
