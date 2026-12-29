# Navigation Card

[![CI](https://github.com/wmandra/lovelace-navigation-card/actions/workflows/ci.yml/badge.svg)](https://github.com/wmandra/lovelace-navigation-card/actions/workflows/ci.yml)

A top navigation bar for Home Assistant wall dashboards.

- An optional **left anchor** and **right anchor** (text, icon, a clock with date, or any card).
- A centered row of **items**.
- A **second row** that drops down under the items. It can be **any card** (for example a [horizontal scroller](https://github.com/wmandra/lovelace-horizontal-scroller-card)), and each item can have its own.
- Opens and closes with an animation, and keeps working across views: after you navigate from an open row, the new page shows the row open and slides it closed.
- Config can come from a **dashboard-level template**, so every view uses one definition.
- Items, anchors and dots can be shown or hidden by conditions (entity state, screen width).

The card is generic. Names, rooms, entities and fonts come from your config and CSS variables.

## Install

Copy `lovelace-navigation-card.js` to `config/www/` and add it as a resource of type JavaScript module (`/local/lovelace-navigation-card.js`). HACS custom repository support is included but untested.

## Example

```yaml
type: custom:navigation-card
left:
  name: Home
  path: welcome
right:
  content: clock        # clock with date
items:
  - name: Rooms
    active_paths: [great_room, kitchen]
    second_row:
      type: custom:horizontal-scroller-card
      cards:
        - type: tile
          entity: light.kitchen
  - name: Cameras
    path: cameras
  - name: More
    indicator:
      conditions: { condition: state, entity: alarm_control_panel.home, state_not: disarmed }
      color: "#f59e0b"
    second_row:
      type: markdown
      content: Anything goes here
```

## Options

| Option | Default | Description |
| --- | --- | --- |
| `template` | none | Name under `navigation_templates` in the dashboard (see below). |
| `mode` | `bar` | `bar` is the navigation bar with drop-downs. `page` shows the cards of the items in the page itself (see below). |
| `visible` | always | A condition for the whole card, for example `{condition: screen, min_width: 768}` to show the bar only on wider screens. Put it in a template and every view that uses the template follows. A hidden card takes no room. Same conditions as below. |
| `items` | `[]` | The centered top row. |
| `left`, `right` | none | Anchors. Leave out to hide. |
| `animation_duration` | `250` | Milliseconds for the drop-down. Switching between rows is instant: a fade would stop blurred buttons from showing the page behind them. |
| `overlay` | `true` | The drop-down floats over the page. `false` pushes the content below down. |
| `close_on_navigate` | `true` | After navigating from an open row, the new page shows it open and slides it closed. |
| `haptic` | `false` | A light tick on the phone when the card handles a tap: an item or anchor in the bar, opening a drop-down, or a tile in page mode. The card sends Home Assistant's `haptic` event (type `selection`) on the window, and the Home Assistant app turns it into a vibration. Nothing happens on a desktop browser. Taps on the cards inside a drop-down or a tile are those cards' own and give no tick. Unverified on a phone. |
| `drawer_background` | transparent | Any CSS `background` for the drop-down row, for example a dark gradient so the row stays readable over a camera picture: `linear-gradient(to bottom, rgba(0, 0, 0, 0.7), rgba(0, 0, 0, 0))`. A view's card can set it to override the template; an item or one `second_row` entry can set its own (most specific wins). `--navigation-card-drawer-background` does the same for the whole card from CSS. |
| `style` | none | CSS added inside the card, for example `:host { --navigation-card-font-family: Urbanist; }`. Put it in a template and every view that uses the template gets it. (`card_mod:` on a view's card is not read from a template, because card-mod only looks at the card's own config.) |

### Items

| Option | Description |
| --- | --- |
| `name`, `icon` | Label and/or icon. |
| `path` | Where a tap goes. Without a leading `/` it is a view of the current dashboard. |
| `tap_action` | `navigate` (`navigation_path`), `url` (`url_path`, `new_tab`), `none`, or any other action, which is passed to Home Assistant. |
| `active_paths` | More paths that mark the item active (underline). Same rules as `path`. |
| `drawer_background` | Background for this item's drop-down (see the card option). |
| `second_row` | A card config, or a list of `{card, paths, drawer_background}` entries; the first whose `paths` match the current page is used, one without `paths` is the fallback. Created on first open. |
| `type` | `areas`: the second row is built from the dashboard's `area_templates` (see below). Cannot be combined with `second_row`. |
| `visible` | Condition (or list, all must hold). |
| `indicator` | `conditions` and `color`: a small dot on the item while the condition holds. |

### Anchors

| Option | Description |
| --- | --- |
| `content` | `text` (default for `left`), `clock` (default for `right`) or `card`. |
| `name`, `icon` | For `text`. |
| `card` | For `content: card`. The card handles its own taps. |
| `clock` | `hour12` (default `false`) and `date`: a preset (`full` is the default, `medium`, `month_day`, `short`, `day`), `none` or `false` to hide it, or your own `Intl.DateTimeFormat` options. Uses the Home Assistant language. |
| `path`, `tap_action` | Same as items. Tapping an anchor for the page you are already on closes an open row. |
| `visible` | Condition, for example `{condition: screen, min_width: 900}` to drop an anchor on narrow screens. |

### Conditions

`state` (`entity`, `state`, `state_not`), `numeric_state` (`above`, `below`), `screen` (`min_width`, `max_width`, `media_query`), and `and`, `or`, `not` with `conditions`.

## Rooms from `area_templates` (`type: areas`)

The rooms are defined once, in the dashboard's top-level `area_templates` key (shared with the area summary card, which owns its schema; keys of other cards are prefixed with the card's name, so this card reads `navigation_path`, and `name` and `icon` when an entry gives them). An item with `type: areas` builds its second row from it:

```yaml
area_templates:
  great_room:
    navigation_path: great-room
  kitchen:
    navigation_path: kitchen
    icon: mdi:silverware-fork-knife   # optional, else the area's own icon

navigation_templates:
  house:
    items:
      - name: Rooms
        type: areas
        container:                     # the second-row card; a plain string is just its type
          type: custom:horizontal-scroller-card
          track_url: true
        card:                          # one template, applied to every area
          type: button
          show_state: false
          scroller:
            width: 180
```

- **Which areas:** every entry with a non-empty `navigation_path`, in the order of the entries. Leave the path out (or `""`) to leave an area out of the row. Entries are keyed by Home Assistant area id.
- **Name and icon:** the entry's `name` and `icon`, else the area's own. An area that Home Assistant does not know is only used when its entry gives both a `name` and an `icon`.
- **What each card gets:** `name`, `icon`, `tap_action: navigate` to its `navigation_path`, and `scroller: {path}`. In `mode: page` the tile itself navigates, so the area card is created without the navigate action (its name is not a second tap target, and `haptic` covers the whole tile). Anything in the `card` template wins over these, and `scroller` merges (so `width` and `path` both apply).
- **Active item:** the item is underlined on any of the generated paths; an `active_paths` you write is kept in addition.
- **Container:** optional. Left out (or `null`) it is a `vertical-stack`.
- **Area:** every generated card also gets `area: <id>`, so a card such as the area summary card knows its room.
- **Errors:** a missing `card`, a `type` other than `areas`, `second_row` next to `type: areas`, or no area with a `navigation_path` show a message in the card.
- The `area_templates` come from the same dashboard configuration read as `navigation_templates`.

## Page mode (`mode: page`)

For a phone, the rooms are a page, not a bar. With `mode: page` the card draws no top row, anchors or drop-downs: it shows the cards of the items (`type: areas` or a `second_row`) directly in the page.

```yaml
navigation_templates:
  mobile:
    mode: page
    items:
      - name: Rooms
        type: areas
        card:
          type: custom:area-summary-card
          show_background: true
          height: 120
```

- Taps go through Home Assistant's own `navigate` action (the same as any card's `tap_action`), so the browser history behaves as it does for every other tap.
- Generated cards of a `vertical-stack` container (the default) are each wrapped in a tile that navigates to the area's `navigation_path` when tapped (also with Enter or Space). A tap on something inside the card that has its own action (an element with class `tappable`) does that action instead.
- Any other container is shown as it is, with no tile wrapping.
- No title is shown. Items without cards and items that are not `visible` are skipped. `left` and `right` are ignored.
- `--navigation-card-page-gap` (default `8px`) sets the space between tiles and `--navigation-card-tile-radius` their corner radius.

## Visual editor

The editor has the template name and mode at the top, then collapsible **Behavior** (animation, overlay, close on navigate, haptic) and **Appearance** (drawer background, extra CSS) groups. A YAML box below holds `items`, `left`, `right` and `visible`. The card shows a sample in the card picker.

## Templates

Add a top-level `navigation_templates` key to the dashboard (raw configuration editor), then use it in each view:

```yaml
navigation_templates:
  house:
    left: { name: Home, path: welcome }
    right: { content: clock }
    items:
      - name: Cameras
        path: cameras
```

```yaml
type: custom:navigation-card
template: house
animation_duration: 400   # overrides the template
```

Objects merge, lists are replaced. Templates are dashboard-level only. The card reads them with the `lovelace/config` call, which is a different mechanism from decluttering-card; unverified on all Home Assistant versions.

## Styling

CSS variables (set them on the card with card-mod or in a theme): `--navigation-card-font-family`, `--navigation-card-text-color`, `--navigation-card-active-color`, `--navigation-card-selected-color`, `--navigation-card-background`, `--navigation-card-backdrop-filter`, `--navigation-card-drawer-background`, `--navigation-card-padding`, `--navigation-card-item-gap`, `--navigation-card-item-dead-zone`, `--navigation-card-item-min-font-size`, `--navigation-card-item-font-size`, `--navigation-card-item-font-weight`, `--navigation-card-item-opacity`, `--navigation-card-anchor-font-size`, `--navigation-card-clock-font-family`, `--navigation-card-clock-size`, `--navigation-card-clock-weight`, `--navigation-card-clock-line-height`, `--navigation-card-clock-letter-spacing`, `--navigation-card-clock-align` (`right` by default; `left` or `center`), `--navigation-card-date-size`, `--navigation-card-date-weight`, `--navigation-card-z-index`.


### The query string

Navigating keeps the current page's query string, for example `?kiosk`: on `/dashboard/welcome?kiosk`, a tap on an item with `path: cameras` goes to `/dashboard/cameras?kiosk`. This applies to items, the left and right corners, the tiles of a page-mode card, and to `navigate` actions (`tap_action`, `hold_action`, `double_tap_action`) in the cards of a drop-down or a corner. It does not apply to:

- a path with its own query (`music?room=kitchen` is used as written);
- a path on another dashboard (for example `/config`);
- Home Assistant's own `edit` flag, which is never carried over.

The query is read when the card or the drop-down is built, so a tile keeps the query the page had at that time. Cards outside the navigation card, such as the mobile navbar, are not changed.

### Date formats

```yaml
right:
  content: clock
  clock:
    date: medium       # full | medium | month_day | short | day | none | false
```

In English: `full` Sunday, December 27 · `medium` Sun, Dec 27 · `month_day` December 27 · `short` 12/27 · `day` Sunday. For anything else pass Intl options, for example `date: {weekday: short, day: numeric}`. With the date hidden the card is shorter by the height of the date row.

### Hit areas and fitting

Every tappable box reaches the outer edge of the card: `--navigation-card-padding` moves the content inside the boxes, it never shrinks them. The left and right boxes have the same width (the width of the clock face, `00:00`, or of the widest other content, plus the padding), so the row of items is centred on the screen even when one side is hidden. Row items are as tall as the bar.

`--navigation-card-item-gap` (default 48px) is the distance between the text of two neighbouring items. The hit boxes of two neighbours meet in the middle of that gap, minus `--navigation-card-item-dead-zone` (default 8px), a strip between them that does nothing when tapped. A gap smaller than the dead zone is the dead zone.

When the items do not fit, the gap shrinks first (never below the dead zone plus 8px), then the item text, down to `--navigation-card-item-min-font-size` (default 16px). After that the row is clipped. Drop items with a per-item `visible` screen condition for smaller screens. The date is not part of the fitting: it sits under the clock, right-aligned, at its own size, and it can be wider than the clock without changing the corner width or taking taps from the row. The text of Home, the items and the clock digits is aligned to the bottom of the clock line, with the date hanging below; the hit boxes still run the full height of the card.

`--navigation-card-anchor-gap` is no longer used.

### The line under an item

An item shows a 2px line under it in one of two colours:

- **Active** (`--navigation-card-active-color`, default `var(--primary-color)`): the current page belongs to the item ("you are here"): its `path` or one of its `active_paths` matches the address, or a room page for `type: areas`.
- **Selected** (`--navigation-card-selected-color`, default `var(--accent-color)`): the item's drop-down is open.

An item can be both, for example when you open More while on one of its pages. Then the active colour wins. Open or active items are shown at full brightness, the others at `--navigation-card-item-opacity`.

### Buttons in a drop-down row

When a second row (or the card made by `type: areas`) is a `custom:horizontal-scroller-card` that has no `item_style` or `active_item_style` of its own, the card gives it a look made from theme variables. Each setting is its own `--navigation-card-button-*` variable first, then the theme's `ha-card` variable, so by default the buttons look like any other card:

| Variable | Falls back to |
|---|---|
| `--navigation-card-button-background` | `--ha-card-background`, then `--card-background-color` |
| `--navigation-card-button-active-background` | the button background (the button of the page you are on) |
| `--navigation-card-button-backdrop-filter` | `--ha-card-backdrop-filter`, else none |
| `--navigation-card-button-border` | the whole border: `--ha-card-border-width` and `--ha-card-border-color` |
| `--navigation-card-button-radius` | `--ha-card-border-radius`, else 12px |
| `--navigation-card-button-box-shadow` | `--ha-card-box-shadow`, else none |
| `--navigation-card-button-height` | 90px |

The button card inside is made clear, so only the wrapper paints the glass. Set `item_style` or `active_item_style` on the scroller to replace the default completely.

## Notes

- The drop-down overlays the page by default, so opening it never changes the page height. It sits above later cards through `z-index`; whether a sections view lets it escape its cell is unverified.
- Open state and the last path are kept in the page (and in `sessionStorage` for reloads), because each view builds its own copy of the card.
- Not built: hold actions, a visual editor for items (YAML editor instead), swipe gestures.

## Development

`python tests/run_tests.py` runs the browser tests (Playwright, Chromium) against `tests/harness.html`, which stubs the Home Assistant pieces. Set `CHROME_PATH` to use an installed Chrome.

## License

MIT
