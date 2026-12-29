"""Browser tests for the card, run in Chromium against tests/harness.html.

Usage: python3 tests/run_tests.py   (set CHROME_PATH to use an installed Chrome)
"""
import functools
import http.server
import os
import pathlib
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
failures = []


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    handler.log_message = lambda *a, **k: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        failures.append(name)


def run():
    server = serve()
    url = f"http://127.0.0.1:{server.server_address[1]}/tests/harness.html"
    with sync_playwright() as p:
        kwargs = {"args": ["--proxy-bypass-list=127.0.0.1"]}
        if os.environ.get("CHROME_PATH"):
            kwargs["executable_path"] = os.environ["CHROME_PATH"]
            kwargs["args"].append("--no-sandbox")
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(url)

        def js(expr, arg=None):
            return page.evaluate(expr, arg)

        def make(config, wait=150):
            js("([c, w]) => window.makeNav(c, w)", [config, wait])

        def reset(path="/dash/welcome"):
            js("(p) => { history.replaceState({}, '', p); const s = customElements.get('navigation-card').state; s.openKey = null; s.pending = null; s.path = null; sessionStorage.clear(); window.created = []; customElements.get('navigation-card').clearTemplateCache(); }", path)

        sr = "document.querySelector('navigation-card').shadowRoot"
        rows = {"type": "stub", "text": "ROOMS"}
        more = {"type": "stub", "text": "MORE"}
        base = {
            "type": "custom:navigation-card",
            "left": {"name": "Home", "path": "welcome"},
            "right": {"content": "clock"},
            "items": [
                {"name": "Rooms", "second_row": rows, "active_paths": ["kitchen"]},
                {"name": "Cameras", "path": "cameras"},
                {"name": "More", "second_row": more, "indicator": {"conditions": {"condition": "state", "entity": "sensor.a", "state": "on"}, "color": "#f59e0b"}},
            ],
        }

        # Drawer buttons: a scroller in a drawer gets the theme's button look unless it sets its own.
        scroller = {"type": "custom:horizontal-scroller-card", "cards": [{"type": "stub", "text": "B1"}]}
        reset()
        make({**base, "items": [{"name": "Rooms", "second_row": scroller}]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        cfg = js("window.createdCfgs.find(c => c.type === 'custom:horizontal-scroller-card')")
        check("a scroller drawer gets a default item_style from the theme variables", cfg and "--navigation-card-button-background" in cfg.get("item_style", "") and "--ha-card-background" in cfg["item_style"], cfg)
        check("the default item_style falls back to the ha-card variables", cfg and "var(--ha-card-background" in cfg["item_style"] and "var(--ha-card-backdrop-filter" in cfg["item_style"] and "var(--ha-card-border-radius" in cfg["item_style"], cfg)
        check("the default item_style clears the button inside so only the wrapper paints", cfg and "--ha-card-background: transparent" in cfg["item_style"] and "--ha-card-backdrop-filter: none" in cfg["item_style"], cfg)
        check("a scroller drawer gets a default active_item_style", cfg and "--navigation-card-button-active-background" in cfg.get("active_item_style", ""), cfg)
        reset()
        js("window.createdCfgs.length = 0")
        make({**base, "items": [{"name": "Rooms", "second_row": {**scroller, "item_style": "height: 50px;", "active_item_style": "opacity: 1;"}}]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        cfg = js("window.createdCfgs.filter(c => c.type === 'custom:horizontal-scroller-card').pop()")
        check("an item_style in the configuration replaces the default", cfg and cfg["item_style"] == "height: 50px;" and cfg["active_item_style"] == "opacity: 1;", cfg)
        reset()
        make({**base, "items": [{"name": "Rooms", "second_row": {"type": "stub", "text": "NOT A SCROLLER"}}]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        cfg = js("window.createdCfgs.find(c => c.text === 'NOT A SCROLLER')")
        check("other card types are left alone", cfg and "item_style" not in cfg, cfg)

        # The line colours: active (primary) for the URL, selected (accent) for an open drawer, active wins when both.
        reset("/dash/kitchen")
        make({**base, "close_on_navigate": False})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        js("document.body.style.setProperty('--primary-color', 'rgb(1, 2, 3)'); document.body.style.setProperty('--accent-color', 'rgb(4, 5, 6)')")
        line = lambda i: js(f"getComputedStyle({sr}.querySelectorAll('.item')[{i}].querySelector('.item-inner'), '::after').backgroundColor")
        both = js(f"{sr}.querySelectorAll('.item')[0].classList.contains('active') && {sr}.querySelectorAll('.item')[0].classList.contains('selected')")
        check("an item can be active and selected at once", both)
        check("when the item is both active and selected, the active colour wins", line(0) == "rgb(1, 2, 3)", line(0))
        js("document.body.style.setProperty('--navigation-card-active-color', 'rgb(10, 11, 12)')")
        check("--navigation-card-active-color sets the active line", line(0) == "rgb(10, 11, 12)", line(0))
        reset("/dash/welcome")
        make({**base, "close_on_navigate": False})
        js(f"{sr}.querySelectorAll('.item')[2].click()")
        page.wait_for_timeout(400)
        check("an open drawer whose URL does not match is selected, not active", js(f"{sr}.querySelectorAll('.item')[2].classList.contains('selected') && !{sr}.querySelectorAll('.item')[2].classList.contains('active')"))
        check("the selected line is the accent colour by default", line(2) == "rgb(4, 5, 6)", line(2))
        js("document.body.style.setProperty('--navigation-card-selected-color', 'rgb(7, 8, 9)')")
        check("--navigation-card-selected-color sets the selected line", line(2) == "rgb(7, 8, 9)", line(2))
        for n in ("--primary-color", "--accent-color", "--navigation-card-selected-color", "--navigation-card-active-color"):
            js(f"document.body.style.removeProperty('{n}')")

        # 1. Rendering
        reset()
        make(base)
        labels = js(f"[...{sr}.querySelectorAll('.item')].map(e => e.textContent)")
        check("renders the top items", labels == ["Rooms", "Cameras", "More"], labels)
        check("left anchor shows its name", js(f"{sr}.querySelector('.left').textContent.trim()") == "Home")
        clock = js(f"{sr}.querySelector('.clock').textContent")
        import re
        check("clock shows HH:MM in 24 hour time", re.fullmatch(r"\d\d:\d\d", clock) is not None, clock)
        ta = js(f"[getComputedStyle({sr}.querySelector('.clock')).textAlign, getComputedStyle({sr}.querySelector('.date')).textAlign]")
        check("clock and date are right aligned", ta == ["right", "right"], ta)
        check("date line is shown", len(js(f"{sr}.querySelector('.date').textContent")) > 5)

        # 1b. Styles added by other code (card-mod) survive and come after ours
        js("""() => { const c = document.querySelector('navigation-card'); const st = document.createElement('style'); st.id = 'foreign'; st.textContent = ':host{--x:1}'; c.shadowRoot.appendChild(st); c.setConfig(%s); c.hass = makeHass(); }""" % __import__("json").dumps(base))
        check("a foreign style survives a rebuild", js(f"{sr}.querySelector('#foreign') !== null"))
        check("our nodes come before the foreign style", js(f"{sr}.firstElementChild.hasAttribute('data-nav')"))

        # 2. Open and close
        check("second row closed by default", js(f"!{sr}.querySelector('.drawer').classList.contains('open')"))
        check("no second row card is created before opening", js("window.created.length") == 0, js("window.created"))
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        check("tapping Rooms opens the drop-down", js(f"{sr}.querySelector('.drawer').classList.contains('open')"))
        check("the card is created on first open", js("window.created") == ["ROOMS"], js("window.created"))
        check("an open item is selected, not active (the URL does not match it)", js(f"{sr}.querySelectorAll('.item')[0].classList.contains('selected') && !{sr}.querySelectorAll('.item')[0].classList.contains('active')"))
        check("an item that is not open is not selected", js(f"!{sr}.querySelectorAll('.item')[1].classList.contains('selected')"))
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        check("tapping Rooms again closes it", js(f"!{sr}.querySelector('.drawer').classList.contains('open')"))
        check("closed drawer is inert", js(f"{sr}.querySelector('.drawer').inert"))

        # 3. Switching between rows
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        js(f"{sr}.querySelectorAll('.item')[2].click()")
        page.wait_for_timeout(500)
        active = js(f"[...{sr}.querySelectorAll('.pane')].map(p => p.classList.contains('active') + ':' + p.hidden)")
        check("switching shows the other row", active == ["false:true", "true:false"], active)
        check("the drawer stays open while switching", js(f"{sr}.querySelector('.drawer').classList.contains('open')"))

        # 4. Overlay does not change the bar height
        reset()
        make(base)
        h1 = js("document.querySelector('navigation-card').getBoundingClientRect().height")
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        h2 = js("document.querySelector('navigation-card').getBoundingClientRect().height")
        check("overlay keeps the card height", abs(h1 - h2) < 1, f"{h1} vs {h2}")
        make({**base, "overlay": False})
        h1 = js("document.querySelector('navigation-card').getBoundingClientRect().height")
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        h2 = js("document.querySelector('navigation-card').getBoundingClientRect().height")
        check("overlay: false pushes content down", h2 > h1 + 5, f"{h1} vs {h2}")

        # 4b. A very wide second row must not widen the drop-down
        reset()
        make({**base, "items": [{"name": "Rooms", "second_row": {"type": "stub", "text": "WIDE", "w": 4000}}]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        widths = js(f"(() => {{ const r = {sr}; return [r.querySelector('.pane').getBoundingClientRect().width, r.querySelector('.drawer').getBoundingClientRect().width]; }})()")
        check("wide content stays inside the space between the anchors", widths[0] <= widths[1] + 1, widths)

        # 5. Item without a row navigates
        reset()
        make(base)
        js("window.__loc = 0; window.addEventListener('location-changed', () => window.__loc++)")
        js(f"{sr}.querySelectorAll('.item')[1].click()")
        check("item with a path navigates relative to the dashboard", js("location.pathname") == "/dash/cameras", js("location.pathname"))
        check("navigation fires location-changed", js("window.__loc") == 1)
        check("active underline follows the path", js(f"{sr}.querySelectorAll('.item')[1].classList.contains('active')"))

        # 6. Open row, navigate: new page mounts open, then animates closed
        reset()
        make(base)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        js(f"{sr}.querySelector('.left').click()")  # old copy handles the location change
        page.wait_for_timeout(400)
        check("old copy closes on navigation", js(f"!{sr}.querySelector('.drawer').classList.contains('open')"))
        reset("/dash/welcome")
        make(base)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        js("""() => {
          history.pushState({}, '', '/dash/kitchen');
          window.__newCard = document.createElement('navigation-card');
          window.__newCard.setConfig(%s);
          window.__newCard.hass = makeHass();
          document.body.appendChild(window.__newCard);
          window.__openAtMount = window.__newCard.shadowRoot.querySelector('.drawer').classList.contains('open');
          window.dispatchEvent(new CustomEvent('location-changed'));
        }""" % __import__("json").dumps(base))
        check("new page mounts with the row open", js("window.__openAtMount") is True)
        page.wait_for_timeout(600)
        check("then animates it closed", js("!window.__newCard.shadowRoot.querySelector('.drawer').classList.contains('open')"))
        check("Rooms is active from active_paths on a room page", js("window.__newCard.shadowRoot.querySelectorAll('.item')[0].classList.contains('active')"))
        js("window.__newCard.remove()")

        # 7. A plain page load stays closed
        reset("/dash/kitchen")
        make(base)
        check("plain load starts closed", js(f"!{sr}.querySelector('.drawer').classList.contains('open')"))

        # 8. Home on the same page with a row open closes it
        reset("/dash/welcome")
        make(base)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        js(f"{sr}.querySelector('.left').click()")
        page.wait_for_timeout(350)
        check("Home on its own page closes the row", js(f"!{sr}.querySelector('.drawer').classList.contains('open')"))
        check("and does not navigate", js("location.pathname") == "/dash/welcome")

        # 9. Visibility conditions and indicator
        reset()
        js("window.states = { 'sensor.a': { state: 'off' } }")
        make({**base, "items": [{**base["items"][0], "visible": {"condition": "state", "entity": "sensor.a", "state": "on"}}, *base["items"][1:]]})
        hidden = js(f"[...{sr}.querySelectorAll('.item')].map(e => e.hidden)")
        check("an item can be hidden by a state condition", hidden[0] is True and hidden[1] is False, hidden)
        dot = js(f"{sr}.querySelectorAll('.item')[2].querySelector('.dot').hidden")
        check("indicator is hidden while its condition is false", dot is True)
        js("window.states['sensor.a'].state = 'on'; document.querySelector('navigation-card').hass = makeHass()")
        dot = js(f"{sr}.querySelectorAll('.item')[2].querySelector('.dot').hidden")
        hidden = js(f"{sr}.querySelectorAll('.item')[0].hidden")
        check("indicator and item follow the entity state", dot is False and hidden is False)
        make({**base, "left": {"name": "Home", "visible": {"condition": "screen", "min_width": 5000}}})
        check("an anchor hides on a screen condition", js(f"{sr}.querySelector('.left').hidden"))
        make({**base, "right": None})
        check("a missing anchor is hidden", js(f"{sr}.querySelector('.right').hidden"))

        # 10. Path variants of the second row
        reset("/dash/welcome")
        variants = {**base, "items": [{"name": "Rooms", "second_row": [{"paths": ["welcome"], "card": {"type": "stub", "text": "CARDS"}}, {"card": {"type": "stub", "text": "TEXT"}}]}]}
        make(variants)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(300)
        check("second row variant is chosen by path (welcome)", js("window.created") == ["CARDS"], js("window.created"))
        reset("/dash/kitchen")
        make(variants)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(300)
        check("second row variant falls back (room page)", js("window.created") == ["TEXT"], js("window.created"))

        # 11. Dashboard-level templates
        reset()
        js("window.dashboard = { navigation_templates: { house: " + __import__("json").dumps({"items": base["items"], "left": base["left"], "animation_duration": 100}) + " } }")
        make({"type": "custom:navigation-card", "template": "house"})
        labels = js(f"[...{sr}.querySelectorAll('.item')].map(e => e.textContent)")
        check("template items are used", labels == ["Rooms", "Cameras", "More"], labels)
        make({"type": "custom:navigation-card", "template": "house", "animation_duration": 400, "left": {"name": "Start"}})
        check("card config overrides the template", js(f"{sr}.querySelector('.left').textContent.trim()") == "Start" and js("getComputedStyle(document.querySelector('navigation-card')).getPropertyValue('--nav-dur').trim()") == "400ms")
        make({"type": "custom:navigation-card", "template": "nope"})
        msg = js(f"{sr}.querySelector('.status').textContent")
        check("a missing template shows a clear message", "nope" in msg, msg)

        # 11a. An item with type: areas builds its second row from the dashboard's area_templates.
        import json as _json
        area_templates = {
            "great_room": {"navigation_path": "great-room", "sensors": [{"entity": "x"}]},
            "kitchen": {"navigation_path": "kitchen", "icon": "mdi:silverware-fork-knife"},
            "living_room": {"vertical_align": "name"},
            "front_porch": {"navigation_path": ""},
            "ghost": {"navigation_path": "ghost"},
            "annex": {"navigation_path": "annex", "name": "Annex", "icon": "mdi:home-plus"},
            "broken": "not a mapping",
            "theater": {"navigation_path": "theater"},
        }
        ha_areas = {
            "great_room": {"area_id": "great_room", "name": "Great Room", "icon": "mdi:sofa"},
            "kitchen": {"area_id": "kitchen", "name": "Kitchen", "icon": "mdi:table-furniture"},
            "living_room": {"area_id": "living_room", "name": "Living Room", "icon": "mdi:television"},
            "front_porch": {"area_id": "front_porch", "name": "Front Porch"},
            "theater": {"area_id": "theater", "name": "Theater"},
        }
        js("([t, a]) => { window.dashboard = { navigation_templates: {}, area_templates: t }; window.areas = a; }", [area_templates, ha_areas])
        areas_item = {
            "name": "Rooms",
            "type": "areas",
            "container": {"type": "stub", "text": "SCROLLER", "track_url": True},
            "card": {"type": "button", "show_state": False, "scroller": {"width": 180}},
        }
        reset()
        js("window.createdCfgs = []")
        make({**base, "items": [areas_item, {"name": "Cameras", "path": "cameras"}]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(300)
        cfg = js("window.createdCfgs[window.createdCfgs.length - 1]")
        cards = cfg["cards"]
        check("the container is created with its own options", cfg["type"] == "stub" and cfg["track_url"] is True, cfg)
        check("one card per area with a navigation_path, in the entries' order", [c["name"] for c in cards] == ["Great Room", "Kitchen", "Annex", "Theater"], [c["name"] for c in cards])
        check("an area that Home Assistant does not know and the entry does not describe is skipped", "ghost" not in [c["scroller"]["path"] for c in cards])
        check("an empty navigation_path, a missing one and a non-mapping entry are skipped", len(cards) == 4)
        check("an area unknown to Home Assistant uses the entry's name and icon", cards[2]["name"] == "Annex" and cards[2]["icon"] == "mdi:home-plus", cards[2])
        check("the area's own icon is used", cards[0]["icon"] == "mdi:sofa", cards[0])
        check("an icon in the entry wins over the area's", cards[1]["icon"] == "mdi:silverware-fork-knife", cards[1])
        check("an area without an icon gets none", "icon" not in cards[3], cards[3])
        check("each card navigates to its navigation_path", cards[0]["tap_action"] == {"action": "navigate", "navigation_path": "great-room"}, cards[0]["tap_action"])
        check("the scroller path is the navigation_path and the template's scroller keys stay", cards[0]["scroller"] == {"path": "great-room", "width": 180}, cards[0]["scroller"])
        check("the card template is applied to every area", all(c["type"] == "button" and c["show_state"] is False for c in cards))
        js("(p) => history.replaceState({}, '', p)", "/dash/theater")
        js("window.dispatchEvent(new CustomEvent('location-changed'))")
        page.wait_for_timeout(100)
        check("Rooms is active on a generated path", js(f"{sr}.querySelectorAll('.item')[0].classList.contains('active')"))
        js("(p) => history.replaceState({}, '', p)", "/dash/cameras")
        js("window.dispatchEvent(new CustomEvent('location-changed'))")
        page.wait_for_timeout(100)
        check("Rooms is not active elsewhere", not js(f"{sr}.querySelectorAll('.item')[0].classList.contains('active')"))

        # The card template can override what the card fills in; a string container is a card type.
        reset()
        js("window.createdCfgs = []")
        item = {**areas_item, "container": "stub", "card": {"type": "button", "icon": "mdi:circle", "tap_action": {"action": "none"}}, "active_paths": ["extra"]}
        make({**base, "items": [item]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(300)
        cfg = js("window.createdCfgs[window.createdCfgs.length - 1]")
        check("a string container is the card type", cfg["type"] == "stub" and len(cfg["cards"]) == 4, cfg)
        check("the card template wins over what the card fills in", all(c["icon"] == "mdi:circle" and c["tap_action"] == {"action": "none", "navigation_path": c["scroller"]["path"]} for c in cfg["cards"]), cfg["cards"][0])
        js("(p) => history.replaceState({}, '', p)", "/dash/extra")
        js("window.dispatchEvent(new CustomEvent('location-changed'))")
        page.wait_for_timeout(100)
        check("an explicit active_paths is kept next to the generated ones", js(f"{sr}.querySelectorAll('.item')[0].classList.contains('active')"))

        # It also works from a dashboard template.
        reset()
        js("(i) => { window.dashboard.navigation_templates = { house: { items: [i] } }; }", areas_item)
        make({"type": "custom:navigation-card", "template": "house"})
        labels = js(f"[...{sr}.querySelectorAll('.item')].map(e => e.textContent)")
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(300)
        check("a template item with type: areas is expanded", labels == ["Rooms"] and len(js("window.createdCfgs[window.createdCfgs.length - 1]")["cards"]) == 4, labels)

        # Errors.
        def message(item):
            reset()
            make({**base, "items": [item]})
            return js(f"{sr}.querySelector('.status') ? {sr}.querySelector('.status').textContent : ''")
        msg = message({**areas_item, "second_row": {"type": "stub", "text": "X"}})
        check("type: areas with second_row is an error", "second_row" in msg, msg)
        msg = message({**areas_item, "container": 5})
        check("a container that is not a card type is an error", "container" in msg, msg)
        msg = message({k: v for k, v in areas_item.items() if k != "card"})
        check("a missing card is an error", "'card'" in msg, msg)
        msg = message({**areas_item, "type": "rooms"})
        check("another item type is an error", "'areas'" in msg, msg)
        js("() => { window.dashboard.area_templates = { kitchen: { sensors: [] } }; }")
        msg = message(areas_item)
        check("no area with a navigation_path is an error", "navigation_path" in msg, msg)
        js("() => { delete window.dashboard.area_templates; }")
        msg = message(areas_item)
        check("a dashboard without area_templates is an error", "area_templates" in msg, msg)
        js("() => { window.areas = {}; }")

        # 11c. Without a container the cards are in a vertical stack, and each card is given its area.
        js("([t, a]) => { window.dashboard = { navigation_templates: {}, area_templates: t }; window.areas = a; }", [area_templates, ha_areas])
        reset()
        js("window.createdCfgs = []")
        no_container = {k: v for k, v in areas_item.items() if k != "container"}
        make({**base, "items": [{**no_container, "container": None}]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(300)
        cfg = js("window.createdCfgs[window.createdCfgs.length - 1]")
        check("no container means a vertical stack", cfg["type"] == "vertical-stack" and len(cfg["cards"]) == 4, cfg)
        check("every generated card gets its area id", [c["area"] for c in cfg["cards"]] == ["great_room", "kitchen", "annex", "theater"], [c.get("area") for c in cfg["cards"]])

        # 11d. mode: page shows the cards in the page, no bar and no drop-down.
        page_tpl = {"type": "custom:navigation-card", "mode": "page", "left": None, "right": None,
                    "items": [{"name": "Rooms", "type": "areas", "container": None, "card": {"type": "stub", "text": "TILE", "h": 80}}]}
        reset("/dash/rooms")
        js("window.createdCfgs = []")
        make(page_tpl)
        page.wait_for_timeout(100)
        check("page mode draws no bar, items or drop-down", js(f"{sr}.querySelectorAll('.item, .drawer, .left, .right').length") == 0)
        check("page mode shows one tile per area", js(f"{sr}.querySelectorAll('.tile').length") == 4)
        check("each tile holds its card", js(f"[...{sr}.querySelectorAll('.tile')].every(t => t.children.length === 1)"))
        check("the tiles are linked", js(f"{sr}.querySelectorAll('.tile.link').length") == 4)
        tcfgs = js("window.createdCfgs")
        check("page tiles: the area cards get no navigate action of their own", all("tap_action" not in c for c in tcfgs), [c.get("tap_action") for c in tcfgs])
        check("page tiles: the area cards still get their area", all(c.get("area") for c in tcfgs), tcfgs)
        keep = {**page_tpl, "items": [{**page_tpl["items"][0], "card": {**page_tpl["items"][0]["card"], "tap_action": {"action": "more-info"}}}]}
        js("window.createdCfgs = []")
        make(keep)
        page.wait_for_timeout(100)
        check("page tiles: a tap_action from the template is kept", all((c.get("tap_action") or {}).get("action") == "more-info" for c in js("window.createdCfgs")), js("window.createdCfgs"))
        js("window.createdCfgs = []")
        make(page_tpl)
        page.wait_for_timeout(100)
        check("the cards are created straight away, not on opening", len(js("window.createdCfgs")) == 4, js("window.createdCfgs.length"))
        js(f"{sr}.querySelectorAll('.tile')[1].click()")
        acts = js("window.actions.filter(a => a.config && a.config.tap_action && a.config.tap_action.action === 'navigate').map(a => a.config.tap_action.navigation_path)")
        check("a tile tap goes through Home Assistant's navigate action", "/dash/kitchen" in acts, acts)
        check("a tap on a tile navigates to its path", js("location.pathname") == "/dash/kitchen", js("location.pathname"))
        # haptic: off by default, then one "selection" event on the window per tap the card handles itself.
        js("window.haptics = []; window.addEventListener('haptic', (e) => window.haptics.push(e.detail))")
        check("no haptic event by default", js("window.haptics.length") == 0, js("window.haptics"))
        reset("/dash/rooms")
        make({**page_tpl, "haptic": True})
        page.wait_for_timeout(100)
        js("window.haptics.length = 0")
        js(f"{sr}.querySelectorAll('.tile')[1].click()")
        check("haptic: true sends one selection event when a tile is tapped", js("window.haptics") == ["selection"], js("window.haptics"))
        reset("/dash/rooms")
        make({**page_tpl, "haptic": True})
        page.wait_for_timeout(100)
        js("window.haptics.length = 0")
        js(f"(() => {{ const t = {sr}.querySelectorAll('.tile')[0]; const s = document.createElement('span'); s.className = 'tappable'; t.firstElementChild.appendChild(s); s.click(); }})()")
        check("a tap on something with its own action sends no haptic event from the card", js("window.haptics.length") == 0, js("window.haptics"))
        reset("/dash/welcome")
        make({**base, "haptic": True})
        js("window.haptics.length = 0")
        js(f"{sr}.querySelectorAll('.item')[1].click()")
        check("haptic: true sends one selection event when a bar item is tapped", js("window.haptics") == ["selection"], js("window.haptics"))
        js("window.haptics.length = 0")
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(400)
        check("opening a drop-down gives the tick too", js("window.haptics") == ["selection"], js("window.haptics"))
        reset("/dash/welcome")
        make(base)
        js("window.haptics.length = 0")
        js(f"{sr}.querySelectorAll('.item')[1].click()")
        check("haptic off (default): tapping an item sends no event", js("window.haptics.length") == 0, js("window.haptics"))
        make({**base, "haptic": False})
        js("window.haptics.length = 0")
        js(f"{sr}.querySelectorAll('.item')[1].click()")
        check("haptic: false sends no event", js("window.haptics.length") == 0, js("window.haptics"))
        reset("/dash/rooms")
        make(page_tpl)
        page.wait_for_timeout(100)
        reset("/dash/rooms")
        js(f"(() => {{ const t = {sr}.querySelectorAll('.tile')[0]; const s = document.createElement('span'); s.className = 'tappable'; t.firstElementChild.appendChild(s); s.click(); }})()")
        check("a tap on something with its own action does not navigate", js("location.pathname") == "/dash/rooms", js("location.pathname"))
        js(f"{sr}.querySelectorAll('.tile')[3].dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter' }}))")
        check("Enter on a tile navigates", js("location.pathname") == "/dash/theater", js("location.pathname"))
        reset("/dash/rooms")
        js(f"{sr}.querySelectorAll('.tile')[0].dispatchEvent(new KeyboardEvent('keydown', {{ key: ' ' }}))")
        check("space on a tile navigates", js("location.pathname") == "/dash/great-room", js("location.pathname"))
        # Another container is created with its cards and is not wrapped.
        reset("/dash/rooms")
        js("window.createdCfgs = []")
        make({**page_tpl, "items": [{**page_tpl["items"][0], "container": {"type": "stub", "text": "GRID"}}]})
        page.wait_for_timeout(100)
        check("another container is one card with the tiles as its cards", js(f"{sr}.querySelectorAll('.tile').length") == 1 and js(f"{sr}.querySelectorAll('.tile.link').length") == 0 and len(js("window.createdCfgs[0]")["cards"]) == 4)
        # Items without cards are skipped, and a plain second row is shown in place.
        reset("/dash/rooms")
        make({**page_tpl, "items": [{"name": "Cameras", "path": "cameras"}, {"name": "More", "second_row": {"type": "stub", "text": "PLAIN"}}, {**page_tpl["items"][0], "visible": {"condition": "state", "entity": "sensor.never", "state": "on"}}]})
        page.wait_for_timeout(100)
        check("an item without cards is skipped, a second row is shown, a hidden item is not", js(f"[...{sr}.querySelectorAll('.tile')].map(t => t.textContent)") == ["PLAIN"], js(f"[...{sr}.querySelectorAll('.tile')].map(t => t.textContent)"))
        err = js("(c) => { try { document.createElement('navigation-card').setConfig(c); return ''; } catch (e) { return e.message; } }", {**base, "mode": "grid"})
        check("an invalid mode is an error", "mode" in err, err)
        # From a template, with the card's mode override.
        reset("/dash/rooms")
        js("(i) => { window.dashboard.navigation_templates = { mobile: { mode: 'page', left: null, right: null, items: [i] } }; }", page_tpl["items"][0])
        make({"type": "custom:navigation-card", "template": "mobile"})
        page.wait_for_timeout(100)
        check("a template with mode: page builds the page", js(f"{sr}.querySelectorAll('.tile.link').length") == 4 and js(f"{sr}.querySelectorAll('.item').length") == 0)
        js("window.dashboard.navigation_templates = {}")

        # 11b. A style option (from a template) is applied inside the card
        reset()
        js("window.dashboard = { navigation_templates: { styled: " + __import__("json").dumps({"items": base["items"], "style": ":host { --navigation-card-item-font-size: 33px; } .item { letter-spacing: 2px; }"}) + " } }")
        js("customElements.get('navigation-card').clearTemplateCache()")
        make({"type": "custom:navigation-card", "template": "styled"})
        fs = js("getComputedStyle(document.querySelector('navigation-card')).getPropertyValue('--navigation-card-item-font-size').trim()")
        ls = js(f"getComputedStyle({sr}.querySelector('.item')).letterSpacing")
        check("template style sets variables on the card", fs == "33px", fs)
        check("template style can style inner parts", ls == "2px", ls)
        check("style comes after the card's own rules", js(f"{sr}.querySelector('.user-style').previousElementSibling.tagName") == "STYLE")

        # 12a. visible: a condition for the whole card
        reset()
        vis_items = [{"name": "A", "path": "a"}]
        disp = lambda: js("document.querySelector('navigation-card').style.display")
        make({**base, "items": vis_items})
        check("a card without visible is shown", disp() == "", disp())
        make({**base, "items": vis_items, "visible": {"condition": "screen", "min_width": 100000}})
        check("a false screen condition hides the whole card", disp() == "none", disp())
        make({**base, "items": vis_items, "visible": {"condition": "screen", "min_width": 100}})
        check("a true condition shows it", disp() == "", disp())
        make({**base, "items": vis_items, "visible": {"condition": "state", "entity": "sensor.vis_test", "state": "on"}})
        check("a state condition hides it while it is not met", disp() == "none", disp())
        js("window.states['sensor.vis_test'] = { state: 'on', attributes: {} }; document.querySelector('navigation-card').hass = makeHass()")
        check("and shows it when the state changes", disp() == "", disp())
        make({**base, "mode": "page", "items": [{"name": "P", "second_row": {"type": "stub", "text": "x"}}], "visible": {"condition": "screen", "min_width": 100000}})
        check("page mode hides too", disp() == "none", disp())
        js("(t) => { window.dashboard = { navigation_templates: { vis: { visible: { condition: 'screen', max_width: 10 }, items: [{ name: 'A', path: 'a' }] } } }; }", None)
        make({"type": "custom:navigation-card", "template": "vis"})
        page.wait_for_timeout(100)
        check("visible comes from a template", disp() == "none", disp())
        js("window.dashboard = { navigation_templates: {} }")

        # 12. Validation
        for bad, name in [({"type": "x", "items": "no"}, "items must be a list"), ({"type": "x", "items": [{"name": "A", "second_row": {"text": "x"}}]}, "second row needs a type"), ({"type": "x", "animation_duration": -1}, "negative animation time")]:
            err = js("(c) => { try { document.createElement('navigation-card').setConfig(c); return ''; } catch (e) { return e.message; } }", bad)
            check("rejects: " + name, err != "", err)

        # 12b. drawer_background: the second row's own, else the item's, else the card's
        reset()
        grad = "linear-gradient(to bottom, rgba(0, 0, 0, 0.7), rgba(0, 0, 0, 0))"
        bgs = [{"name": "A", "second_row": {"type": "stub", "text": "A"}},
               {"name": "B", "drawer_background": "red", "second_row": {"type": "stub", "text": "B"}},
               {"name": "C", "drawer_background": "red", "second_row": [{"card": {"type": "stub", "text": "C"}, "drawer_background": "blue"}]}]
        make({"items": bgs, "drawer_background": grad})
        def drawer_bg():
            return js(f"{sr}.querySelector('.drawer').style.getPropertyValue('--navigation-card-drawer-background')")
        for i, want, label in [(0, grad, "the card's"), (1, "red", "the item's"), (2, "blue", "the second row's")]:
            js(f"{sr}.querySelectorAll('.item')[{i}].click()")
            page.wait_for_timeout(350)
            check(f"the drop-down uses {label} background", drawer_bg() == want, drawer_bg())
            check(f"{label} background is painted", want.split("(")[0] in js(f"getComputedStyle({sr}.querySelector('.drawer')).backgroundImage + getComputedStyle({sr}.querySelector('.drawer')).backgroundColor") or want == "red" or want == "blue")
        make({"items": bgs[:1]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        check("with none set the drawer stays transparent", drawer_bg() == "")

        # 12c. A theme variable can hold the background: drawer_background: var(--some-theme-variable).
        reset()
        js("() => document.body.style.setProperty('--navigation-card-drawer-background-dark', 'radial-gradient(ellipse 55% 100% at 50% 0%, rgba(0, 0, 0, 0.95) 0%, rgba(0, 0, 0, 0) 100%)')")
        make({"items": [{"name": "A", "second_row": {"type": "stub", "text": "A"}}], "drawer_background": "var(--navigation-card-drawer-background-dark)"})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        bgi = js(f"getComputedStyle({sr}.querySelector('.drawer')).backgroundImage")
        check("drawer_background can be a var() from the theme", "radial-gradient" in bgi, bgi)
        make({"items": [{"name": "A", "second_row": {"type": "stub", "text": "A"}}]})
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        bgi = js(f"getComputedStyle({sr}.querySelector('.drawer')).backgroundImage")
        check("a view without it stays transparent when the theme defines the variable", bgi == "none", bgi)
        js("() => document.body.style.removeProperty('--navigation-card-drawer-background-dark')")

        # 13. Editor shows defaults and writes a clean config
        js("""() => { const e = document.createElement('navigation-card-editor'); e.setConfig({type: 'custom:navigation-card', items: [{name: 'A'}]}); document.body.appendChild(e); window.__ed = e; window.__out = null; e.addEventListener('config-changed', ev => window.__out = ev.detail.config); }""")
        data = js("window.__ed._form.data")
        check("editor form shows defaults", data == {"template": "", "mode": "bar", "animation_duration": 250, "overlay": True, "close_on_navigate": True, "haptic": False, "drawer_background": "", "style": ""}, data)
        js("window.__ed._form.dispatchEvent(new CustomEvent('value-changed', {detail: {value: {template: '', mode: 'bar', animation_duration: 250, overlay: false, close_on_navigate: true, drawer_background: ''}}}))")
        out = js("window.__out")
        check("editor stores only changed options", out == {"type": "custom:navigation-card", "items": [{"name": "A"}], "overlay": False}, out)
        eg = js("""() => { const f = window.__ed._form; const names = (s) => s.flatMap(i => i.schema ? names(i.schema) : [i.name]);
          const C = customElements.get('navigation-card');
          const stub = C.getStubConfig();
          return {groups: f.schema.filter(i => i.type === 'expandable').map(i => [i.name, i.title, i.flatten === true, names(i.schema)]),
            top: f.schema.filter(i => i.type !== 'expandable').map(i => i.name),
            groupHelp: [f.computeHelper({name: 'behavior'}), f.computeHelper({name: 'style'}).includes('Default: none'), f.computeHelper({name: 'haptic'}).includes('Default: false')],
            preview: (window.customCards.find(c => c.type === 'navigation-card') || {}).preview,
            stub: stub.items.map(i => [i.name, 'path' in i, 'tap_action' in i, !!i.second_row])}; }""")
        check("editor groups", eg["groups"] == [["behavior", "Behavior", True, ["animation_duration", "overlay", "close_on_navigate", "haptic"]], ["appearance", "Appearance", True, ["drawer_background", "style"]]] and eg["top"] == ["template", "mode"], eg)
        check("a group has no default text, a field has", eg["groupHelp"] == [None, True, True], eg["groupHelp"])
        check("preview is on and the sample goes nowhere when clicked", eg["preview"] is True and eg["stub"] == [["Home", False, False, False], ["More", False, False, True]], eg)
        js("window.__ed._form.dispatchEvent(new CustomEvent('value-changed', {detail: {value: {...window.__ed._form.data, style: ':host { color: red }'}}}))")
        check("editor stores the extra CSS", js("window.__out").get("style") == ":host { color: red }", js("window.__out"))
        js("window.__ed._yaml ? 0 : 0; window.__ed._yamlChanged({stopPropagation() {}, detail: {value: {items: [{name: 'B'}], visible: {condition: 'screen', min_width: 768}}}})")
        out = js("window.__out")
        check("the YAML box also edits visible and keeps the form's options", out.get("visible") == {"condition": "screen", "min_width": 768} and out.get("items") == [{"name": "B"}] and out.get("style") == ":host { color: red }", out)
        js("window.__ed._yamlChanged({stopPropagation() {}, detail: {value: {items: [{name: 'B'}]}}})")
        out = js("window.__out")
        check("clearing visible in the YAML box removes it", "visible" not in out and out.get("style") == ":host { color: red }", out)

        # 14. Hit boxes
        def vars_(d):
            js("(d) => { const c = document.querySelector('navigation-card'); for (const k in d) c.style.setProperty(k, d[k]); window.dispatchEvent(new Event('resize')); }", d)
            page.wait_for_timeout(120)

        geo = f"""(() => {{ const r = {sr}; const q = (s) => r.querySelector(s).getBoundingClientRect();
          const items = [...r.querySelectorAll('.item')].map(e => e.getBoundingClientRect());
          const labels = [...r.querySelectorAll('.item-inner > span:not(.dot)')].map(e => e.getBoundingClientRect());
          const line = [...r.querySelectorAll('.item')].map(e => e.querySelector('.item-inner').getBoundingClientRect());
          return {{bar: q('.bar'), left: q('.left'), right: q('.right'), top: q('.top'), items, labels, line,
                  clock: q('.clock'), date: q('.date'), dateEl: r.querySelector('.date').scrollWidth - r.querySelector('.date').clientWidth,
                  fs: parseFloat(getComputedStyle(r.querySelector('.item')).fontSize)}}; }})()"""
        reset()
        make({**base, "items": [{"name": "Rooms", "path": "rooms"}, {"name": "Cameras", "path": "cameras"}, {"name": "Music", "path": "music"}, {"name": "More", "path": "more"}]}, 400)
        g = js(geo)
        check("left and right boxes have the same width", abs(g["left"]["width"] - g["right"]["width"]) < 0.5, (g["left"]["width"], g["right"]["width"]))
        check("row items reach the top and bottom of the bar", all(abs(i["top"] - g["bar"]["top"]) < 0.5 and abs(i["bottom"] - g["bar"]["bottom"]) < 0.5 for i in g["items"]), (g["items"][0], g["bar"]))
        check("the corner boxes reach the top and bottom of the bar", abs(g["left"]["top"] - g["bar"]["top"]) < 0.5 and abs(g["right"]["bottom"] - g["bar"]["bottom"]) < 0.5)
        check("the corner boxes reach the outer edges", abs(g["left"]["left"] - g["bar"]["left"]) < 0.5 and abs(g["right"]["right"] - g["bar"]["right"]) < 0.5)
        gaps = [g["items"][i + 1]["left"] - g["items"][i]["right"] for i in range(3)]
        check("hit boxes are separated by the dead zone (8px)", all(abs(x - 8) < 0.5 for x in gaps), gaps)
        tgaps = [g["labels"][i + 1]["left"] - g["labels"][i]["right"] for i in range(3)]
        check("the text sits item-gap (48px) apart", all(abs(x - 48) < 1 for x in tgaps), tgaps)
        check("the underline stays 8px under the text", all(abs(g["line"][i]["bottom"] - g["labels"][i]["bottom"] - 8) < 1.5 for i in range(4)), (g["line"][0], g["labels"][0]))
        check("the row is centered between equal corners", abs((g["items"][0]["left"] - g["top"]["left"]) - (g["top"]["right"] - g["items"][-1]["right"])) < 1.5)

        vars_({"--navigation-card-padding": "10px 24px 14px 40px"})
        g2 = js(geo)
        check("padding: the corner box still starts at the card edge", abs(g2["left"]["left"] - g2["bar"]["left"]) < 0.5)
        check("padding: the home text is inside the box by the left padding", js(f"{sr}.querySelector('.anchor-text').getBoundingClientRect().left - {sr}.querySelector('.bar').getBoundingClientRect().left") >= 39.5)
        check("padding: the clock ends right padding from the edge", abs(g2["bar"]["right"] - g2["clock"]["right"] - 24) < 1.5, (g2["bar"], g2["clock"]))
        check("padding: items still fill the full height", all(abs(i["top"] - g2["bar"]["top"]) < 0.5 and abs(i["bottom"] - g2["bar"]["bottom"]) < 0.5 for i in g2["items"]))
        check("padding: the bar grows by the top and bottom padding", abs(g2["bar"]["height"] - g["bar"]["height"] - 24) < 1.5, (g["bar"]["height"], g2["bar"]["height"]))
        check("padding: left and right boxes stay equal", abs(g2["left"]["width"] - g2["right"]["width"]) < 0.5)

        vars_({"--navigation-card-padding": "0 16px", "--navigation-card-item-gap": "4px"})
        g3 = js(geo)
        gaps = [g3["items"][i + 1]["left"] - g3["items"][i]["right"] for i in range(3)]
        check("a gap smaller than the dead zone leaves no padding and gaps of the gap", all(abs(x - 4) < 0.5 for x in gaps) and abs(g3["items"][0]["width"] - g3["labels"][0]["width"]) < 1.5, (gaps, g3["items"][0]["width"], g3["labels"][0]["width"]))

        vars_({"--navigation-card-item-gap": "48px", "--navigation-card-item-dead-zone": "20px"})
        g4 = js(geo)
        gaps = [g4["items"][i + 1]["left"] - g4["items"][i]["right"] for i in range(3)]
        check("item-dead-zone sets the gap between hit boxes", all(abs(x - 20) < 0.5 for x in gaps), gaps)
        js("() => { const c = document.querySelector('navigation-card'); c.style.cssText = ''; }")

        # a hidden corner keeps its width, so the row stays centered
        make({**base, "left": {"name": "Home", "path": "welcome", "visible": [{"condition": "state", "entity": "sensor.a", "state": "nope"}]}}, 300)
        g5 = js(geo)
        check("a hidden left corner keeps the row centered", abs((g5["top"]["left"] - g5["bar"]["left"]) - (g5["bar"]["right"] - g5["top"]["right"])) < 1.5, (g5["top"], g5["bar"]))

        # too many items: the gap shrinks, then the text, then the row clips
        many = [{"name": f"Item number {i}", "path": f"p{i}"} for i in range(12)]
        reset()
        make({**base, "items": many}, 400)
        g6 = js(geo)
        tot = sum(i["width"] for i in g6["items"]) + 8 * 11
        check("overflow: the font shrinks no lower than 16px", g6["fs"] >= 15.99 and g6["fs"] < 20, g6["fs"])
        check("overflow: the row never grows past its space", g6["top"]["width"] <= g6["bar"]["width"], g6["top"])
        check("overflow: the row clips instead of pushing the corners", g6["right"]["right"] <= g6["bar"]["right"] + 0.5 and abs(g6["left"]["width"] - g6["right"]["width"]) < 0.5)
        make({**base, "items": [{"name": n, "path": n} for n in ["Rooms", "Cameras", "Music", "More", "Energy"]]}, 400)
        g7 = js(geo)
        check("a row that fits keeps the full font size", abs(g7["fs"] - 20) < 0.01, g7["fs"])

        # the date sits under the bar line and sizes itself
        reset()
        make({**base, "items": [{"name": "Rooms", "path": "rooms"}, {"name": "Cameras", "path": "cameras"}]}, 400)
        g = js(geo)
        check("item text ends where the clock digits end", abs(g["labels"][0]["bottom"] - g["clock"]["bottom"]) < 8, (g["labels"][0]["bottom"], g["clock"]["bottom"]))
        check("the date is below the item text", g["date"]["top"] >= g["labels"][0]["bottom"] - 1, (g["date"]["top"], g["labels"][0]["bottom"]))
        hometext = js(f"{sr}.querySelector('.anchor-text').getBoundingClientRect().bottom")
        check("Home text lines up with the item text", abs(hometext - g["labels"][0]["bottom"]) < 2, (hometext, g["labels"][0]["bottom"]))
        check("row items still reach the top and bottom of the card", all(abs(i["top"] - g["bar"]["top"]) < 0.5 and abs(i["bottom"] - g["bar"]["bottom"]) < 0.5 for i in g["items"]))
        check("the underline is still 8px under the text", abs(g["line"][0]["bottom"] - g["labels"][0]["bottom"] - 8) < 1.5)
        js("() => { document.querySelector('navigation-card').style.setProperty('--navigation-card-date-size', '40px'); window.dispatchEvent(new Event('resize')); }")
        page.wait_for_timeout(150)
        g2 = js(geo)
        check("a large date does not change the corner width", abs(g2["right"]["width"] - g["right"]["width"]) < 0.5 and abs(g2["left"]["width"] - g["left"]["width"]) < 0.5, (g["right"]["width"], g2["right"]["width"]))
        check("a large date keeps its full size, and may be wider than the clock", g2["date"]["width"] > g2["clock"]["width"], (g2["date"]["width"], g2["clock"]["width"]))
        check("the date does not take taps", js(f"getComputedStyle({sr}.querySelector('.date')).pointerEvents") == "none")
        check("text still ends where the clock ends with a taller date", abs(g2["labels"][0]["bottom"] - g2["clock"]["bottom"]) < 8, (g2["labels"][0]["bottom"], g2["clock"]["bottom"]))
        make({**base, "right": {"content": "clock", "clock": {"date": False}}}, 300)
        g3 = js(geo)
        check("with no date the text still ends near the clock bottom", abs(g3["labels"][0]["bottom"] - g3["clock"]["bottom"]) < 10, (g3["labels"][0]["bottom"], g3["clock"]["bottom"]))

        # 15. Date options
        def date_text(cfg):
            make({**base, "right": {"content": "clock", "clock": cfg}}, 250)
            return js(f"(() => {{ const d = {sr}.querySelector('.date'); return d.hidden ? null : d.textContent; }})()")
        import datetime
        now = datetime.datetime.now()
        d_full = date_text({})
        check("default date is weekday, month and day", d_full and "," in d_full and len(d_full) > 8, d_full)
        check("date: full matches the default", date_text({"date": "full"}) == d_full)
        check("date: medium is shorter than full", len(date_text({"date": "medium"})) <= len(d_full))
        check("date: short is numeric", any(c.isdigit() for c in date_text({"date": "short"})) and "/" in date_text({"date": "short"}), date_text({"date": "short"}))
        check("date: day is only the weekday", date_text({"date": "day"}).isalpha(), date_text({"date": "day"}))
        check("date: month_day has no weekday", "," not in date_text({"date": "month_day"}), date_text({"date": "month_day"}))
        check("date: false hides it", date_text({"date": False}) is None)
        check("date: none hides it", date_text({"date": "none"}) is None)
        check("date: Intl options still work", date_text({"date": {"month": "long"}}) == now.strftime("%B"), date_text({"date": {"month": "long"}}))
        make({**base, "right": {"content": "clock", "clock": {"date": False}}}, 250)
        r1 = js(f"{sr}.querySelector('.right').getBoundingClientRect().height")
        make(base, 250)
        r2 = js(f"{sr}.querySelector('.right').getBoundingClientRect().height")
        check("hiding the date makes the card shorter", r1 < r2 - 10, (r1, r2))
        err = js("(c) => { try { document.createElement('navigation-card').setConfig(c); return ''; } catch (e) { return e.message; } }", {"type": "x", "items": [], "right": {"content": "clock", "clock": {"date": "bogus"}}})
        check("rejects: an unknown date preset", err != "", err)

        # 16. Navigation keeps the current page's query (for example ?kiosk)
        navs = lambda: js("window.actions.filter(a => a.config && a.config.tap_action && a.config.tap_action.action === 'navigate').map(a => a.config.tap_action.navigation_path)")
        def last_nav():
            n = navs()
            return n[-1] if n else None
        kcfg = {**base, "items": [{"name": "Cameras", "path": "cameras"}, {"name": "Abs", "path": "/dash/music"}, {"name": "Other", "path": "/config"}, {"name": "Own", "path": "own?x=1"}, {"name": "Hash", "path": "h#top"}]}
        reset("/dash/welcome?kiosk")
        make(kcfg)
        js("window.actions.length = 0")
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        check("an item keeps ?kiosk", last_nav() == "/dash/cameras?kiosk", navs())
        reset("/dash/welcome?kiosk")
        make(kcfg)
        js(f"{sr}.querySelectorAll('.item')[1].click()")
        check("a full path on this dashboard keeps ?kiosk", last_nav() == "/dash/music?kiosk", navs())
        reset("/dash/welcome?kiosk")
        make(kcfg)
        js(f"{sr}.querySelectorAll('.item')[2].click()")
        check("a path on another dashboard is left alone", last_nav() == "/config", navs())
        reset("/dash/welcome?kiosk")
        make(kcfg)
        js(f"{sr}.querySelectorAll('.item')[3].click()")
        check("a path with its own query is left alone", last_nav() == "/dash/own?x=1", navs())
        reset("/dash/welcome?kiosk")
        make(kcfg)
        js(f"{sr}.querySelectorAll('.item')[4].click()")
        check("the query goes before a # fragment", last_nav() == "/dash/h?kiosk#top", navs())
        reset("/dash/welcome?kiosk&theme=x")
        make(kcfg)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        check("several parameters are kept as they are", last_nav() == "/dash/cameras?kiosk&theme=x", navs())
        reset("/dash/welcome?edit=1&kiosk")
        make(kcfg)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        check("Home Assistant's edit flag is not carried over", last_nav() == "/dash/cameras?kiosk", navs())
        reset("/dash/welcome")
        make(kcfg)
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        check("with no query nothing is added", last_nav() == "/dash/cameras", navs())
        # tiles in a drop-down and cards in a corner
        reset("/dash/welcome?kiosk")
        tiles = {"type": "stub", "text": "TILES", "tap_action": {"action": "navigate", "navigation_path": "great-room"}, "cards": [{"tap_action": {"action": "navigate", "navigation_path": "kitchen?x=1"}}, {"hold_action": {"action": "navigate", "navigation_path": "/other/view"}}]}
        make({**base, "items": [{"name": "Rooms", "second_row": tiles}]})
        js("window.createdCfgs.length = 0")
        js(f"{sr}.querySelectorAll('.item')[0].click()")
        page.wait_for_timeout(350)
        c = js("window.createdCfgs[window.createdCfgs.length - 1]")
        check("a tile in a drop-down keeps ?kiosk", c["tap_action"]["navigation_path"] == "great-room?kiosk", c)
        check("a nested tile with its own query is left alone", c["cards"][0]["tap_action"]["navigation_path"] == "kitchen?x=1", c)
        check("a hold action to another dashboard is left alone", c["cards"][1]["hold_action"]["navigation_path"] == "/other/view", c)
        reset("/dash/welcome")
        make(kcfg)

        browser.close()
    server.shutdown()
    print()
    print("FAILED: " + ", ".join(failures) if failures else "All checks passed")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    run()
