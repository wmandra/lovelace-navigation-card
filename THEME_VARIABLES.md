# Navigation card: theme variables

Set these in a theme (under the theme's name in `themes.yaml`), with card-mod, or in the card's `style` option (for example `:host { --navigation-card-font-family: Urbanist; }`). Each one falls back to the default shown, so you only set what you want to change. Lengths are any CSS length; colors are any CSS color.

## Bar

| Variable | Default | What it does |
| --- | --- | --- |
| `--navigation-card-font-family` | the page font | Font of everything in the card, including the clock (unless the clock has its own). |
| `--navigation-card-text-color` | `--primary-text-color` | Text color. |
| `--navigation-card-background` | `transparent` | Background of the bar. |
| `--navigation-card-backdrop-filter` | `none` | Backdrop blur of the bar. |
| `--navigation-card-padding` | `0 16px` | Space inside the left and right boxes. It moves the content inside the boxes; the tappable boxes still reach the card's outer edge. |
| `--navigation-card-z-index` | `5` | Stacking order of the bar and its drop-down, so an open drop-down sits above later cards. |

## Home text (anchor)

| Variable | Default | What it does |
| --- | --- | --- |
| `--navigation-card-anchor-font-size` | `28px` | Font size of the Home text on the left. |
| `--navigation-card-anchor-font-weight` | `300` | Font weight of the Home text. |

## Row items

| Variable | Default | What it does |
| --- | --- | --- |
| `--navigation-card-item-font-size` | `20px` | Font size of a row item. |
| `--navigation-card-item-font-weight` | `400` | Font weight of a row item. |
| `--navigation-card-item-opacity` | `0.75` | Opacity of an item that is neither open nor active. Open or active items are shown at full brightness. |
| `--navigation-card-item-min-font-size` | `16px` | Smallest the item text may shrink to when the items do not fit. After that the row is clipped. |
| `--navigation-card-item-gap` | `48px` | Distance between the text of two neighbouring items. It shrinks first when items do not fit, but never below the dead zone plus 8px. |
| `--navigation-card-item-dead-zone` | `8px` | A strip between two neighbouring items' tap areas that does nothing when tapped. A gap smaller than the dead zone is the dead zone. |
| `--navigation-card-active-color` | `--primary-color` | Underline color of the item whose page you are on (its `path` or one of its `active_paths` matches). Wins over the selected color when an item is both. |
| `--navigation-card-selected-color` | `--accent-color`, then `--primary-color` | Underline color of the item whose drop-down is open. |

## Clock and date

| Variable | Default | What it does |
| --- | --- | --- |
| `--navigation-card-clock-font-family` | the card's font | Font of the clock and date. |
| `--navigation-card-clock-size` | `60px` | Font size of the clock digits. |
| `--navigation-card-clock-weight` | `200` | Font weight of the clock digits. |
| `--navigation-card-clock-line-height` | `1.1` | Line height of the clock digits. |
| `--navigation-card-clock-letter-spacing` | `-1.5px` | Letter spacing of the clock digits. |
| `--navigation-card-clock-align` | `right` | Alignment of the clock and the date: `right`, `left` or `center`. |
| `--navigation-card-date-size` | `15px` | Font size of the date under the clock. |
| `--navigation-card-date-weight` | `200` | Font weight of the date. |

## Drop-down row

| Variable | Default | What it does |
| --- | --- | --- |
| `--navigation-card-drawer-background` | `transparent` | Background of the drop-down row for the whole card. The `drawer_background` option (on the card, an item or a `second_row` entry) wins; the most specific one applies. Use a dark gradient to keep the row readable over a camera picture. |

## Room tiles (`type: areas` and `page` layouts)

| Variable | Default | What it does |
| --- | --- | --- |
| `--navigation-card-page-gap` | `8px` | Space between tiles. |
| `--navigation-card-tile-radius` | `--ha-card-border-radius`, then `12px` | Corner radius of a tile. |

## Scroller buttons in a drop-down

| Variable | Default | What it does |
| --- | --- | --- |
| `--navigation-card-button-background` | `--ha-card-background`, then `--card-background-color` | Background of a button. Applies when the second row (or the `type: areas` card) is a `custom:horizontal-scroller-card` with no `item_style` or `active_item_style` of its own. |
| `--navigation-card-button-active-background` | the button background | Background of the button for the page you are on. |
| `--navigation-card-button-backdrop-filter` | `--ha-card-backdrop-filter`, else none | Backdrop blur of a button. |
| `--navigation-card-button-border` | `--ha-card-border-width` with `--ha-card-border-color` | The whole border of a button. |
| `--navigation-card-button-radius` | `--ha-card-border-radius`, else `12px` | Corner radius of a button. |
| `--navigation-card-button-box-shadow` | `--ha-card-box-shadow`, else none | Shadow of a button. |
| `--navigation-card-button-height` | `90px` | Height of a button. |

The button variables only apply to the default look. Setting `item_style` or `active_item_style` on the scroller replaces that look completely.

[Back to the README](README.md)
