# Sentinel

[![GitHub release](https://img.shields.io/github/release/GuiPoM/ha-sentinel.svg)](https://github.com/GuiPoM/ha-sentinel/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.8%2B-blue)](https://www.home-assistant.io/)

**Proactive health monitoring for Home Assistant — know when something breaks before you notice the lights aren't responding.**

![Sentinel](icon.png)

> ## ✅ Sentinel 1.0.0 — stable
>
> Sentinel 1.0.0 is the first stable 1.x release. It requires **Home Assistant
> 2026.8.0 or newer**. Home Assistant 2026.7 and older are not supported; stay
> on Sentinel 0.7.4 if you cannot upgrade Home Assistant.
>
> **Before upgrading:** detailed names and raw error messages are disabled by
> default, automatically generated entity IDs may be renamed, and the dashboard
> cards are now bundled. Review the privacy warning and card migration notes
> below. Update automations that refer to renamed entity IDs.

Sentinel watches integrations and physical devices in real time without polling. On Home Assistant OS or Supervised, the Apps provider polls Supervisor at a configurable interval. No YAML or manual entity setup is required.

> ## ⚠️ PRIVACY WARNING — HOME ASSISTANT DATA IS EXPOSED AS PROVIDED
>
> Sentinel keeps detailed integration names and raw setup-error messages **disabled by default**. Home Assistant Core provides these values without anonymizing them; they may contain email addresses, names, account identifiers, hostnames, or other confidential information.
>
> Sentinel does not generate or anonymize this information. If **Expose detailed names and error messages** is enabled, these values may appear in entity names, attributes, events, Recorder, and external integrations. Enable it only if you explicitly accept this exposure. Rename your Home Assistant config entries or leave the option disabled if you do not want these values published.
>
> On upgrade with details disabled, existing automatically generated entity IDs are replaced with neutral identifiers. Update automations that reference those IDs. User-customized names and IDs are preserved: review them yourself if they contain personal information. Previously recorded history and events are not erased by disabling this option.

> ## ⚠️ Home Assistant version requirement
>
> Sentinel 0.8.0 and newer require Home Assistant 2026.8.0 or newer. Version
> 0.8.0 moved to Home Assistant's single-config-entry device
> registry API; the deprecated multi-entry device API is no longer supported.
>
> If you run Home Assistant 2026.7 or older, use Sentinel **0.7.4** and do not
> upgrade to 1.0.0.

---

## What it does

| Without Sentinel | With Sentinel |
|---|---|
| You notice Netatmo stopped reporting — an hour ago | Push notification the moment it fails |
| You check 40 Lovelace cards to find the broken one | One card showing exactly what's down |
| You wonder if the Z-Wave lock is really unavailable | Sentinel tells you — and since when |
| Mosquitto crashed silently and MQTT is down | Sentinel alerts you immediately |

---

## Features

- **Real-time integration monitoring** — listens to HA's internal dispatcher, zero polling
- **Physical device monitoring** — detects unavailable entities (Hue, Z-Wave, Zigbee, Matter...)
- **Apps monitoring** — polls the Supervisor for current app states on Home Assistant OS or Supervised installations
- **Smart noise reduction** — if an integration fails, its devices are suppressed to avoid alert storms
- **Severity levels** — `error` (setup_error, migration_error) vs `warning` (setup_retry)
- **Grace period** — configurable delay before flagging a problem, avoids false positives on startup
- **Failure history** — `failure_count` tracks how many times each item has broken
- **Event bus** — fires `sentinel_item_changed` for use in automations
- **Admin-only reload action** — `sentinel.reload_item` to reload an integration or restart an application
- **Three providers** — integrations, devices, applications (add-ons)

---

## Installation

> **Home Assistant 2026.11 or newer:** Sentinel is not yet in the default Marketplace catalog. Use the button below to add the repository.
>
> **Home Assistant 2026.8 through 2026.10:** Sentinel is not in the default HACS catalog. Use the HACS button below to add the custom repository.
>
> **Home Assistant 2026.7 or older:** use Sentinel **0.7.4**. Sentinel 1.0.0 requires Home Assistant 2026.8.0 or newer.

<!-- ha-marketplace:exclude-start -->
### Home Assistant 2026.11+

[![Open Sentinel in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=GuiPoM&repository=ha-sentinel&category=integration)

### Home Assistant 2026.8–2026.10

[![Open Sentinel in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=GuiPoM&repository=ha-sentinel&category=integration)

After installation, add Sentinel from **Settings → Devices & Services → Add Integration**.

<details>
<summary>Install via HACS (Home Assistant 2026.8–2026.10)</summary>

1. In HACS, go to **Integrations → Custom repositories**.
2. Add `https://github.com/GuiPoM/ha-sentinel` and select **Integration**.
3. Install Sentinel.
4. Restart Home Assistant.
5. Go to **Settings → Devices & Services → Add Integration** and search for **Sentinel**.
6. Sentinel starts immediately with sensible defaults — no configuration required.

</details>

<details>
<summary>Manual installation</summary>

Copy `custom_components/sentinel/` to your `<config>/custom_components/` directory and restart.

</details>
<!-- ha-marketplace:exclude-end -->

---

## Configuration

All options are available via **Settings → Devices & Services → Sentinel → Configure**.
Sentinel works out of the box — configure only what you need to adjust.

| Option | Default | Description |
|---|---|---|
| Fire events on the HA bus | Yes | Fire `sentinel_item_changed` on every state change — required for automations |
| Expose detailed names and error messages | No | Opt in to names and raw errors provided by Home Assistant; read the privacy warning before enabling |
| Grace period (seconds) | 30s | How long an integration must stay failed before being reported (0 = immediate) |
| Excluded integrations | None | Integrations to exclude from monitoring (dropdown, your install) |
| Ignored device sources | None | Device sources to exclude; does not exclude the integration itself |
| Ignored devices | None | Specific devices to exclude |
| Report stopped applications as warning | No | When enabled, stopped applications are reported as warnings |
| Application poll interval (seconds) | 60s | How often Sentinel queries the Supervisor (30–300s) |

### What gets monitored by default

**Integrations** — all user-configured integrations except:
- Internal helpers (`template`, `group`, `input_*`, `automation`, `script`...)
- System domains (`homeassistant`, `hacs`, `sentinel`)
- User-disabled integrations (`disabled_by = user`)

**Devices** — added individually via the **+** button on the Sentinel integration page (opt-in)

**Applications** — all installed applications on HA OS, queried directly from the Supervisor API

### Apps provider (Home Assistant OS or Supervised)

> The Apps provider is only active on Home Assistant OS or Supervised installations. On other installation types it is silently skipped.

**Application states:**

| State | Severity | Meaning |
|---|---|---|
| `started` | `ok` | Running normally |
| `stopped` | `ok` (or `warning` if option enabled) | Intentionally stopped |
| `error` | `error` | Failure on start/stop |
| `unknown` | `warning` | Unknown state |
| `startup` | ignored | Transient — application is starting up |

---

## Entities

### Binary sensors

One `binary_sensor.sentinel_*` per monitored item:

- **`on`** = problem detected
- **`off`** = healthy

**Attributes:**

| Attribute | Description |
|---|---|
| `provider` | `integrations`, `devices`, or `apps` |
| `domain` | Integration domain, device source, or `hassio` for applications |
| `state` | Raw state (e.g. `setup_error`, `unavailable`, `error`) |
| `severity` | `ok`, `warning` or `error` |
| `since` | ISO timestamp of last state change |
| `failure_count` | Number of times this item has failed |
| `can_reload` | Whether reload is supported (integrations + applications) |
| `device_url` | Direct link to the HA device page (devices only) |
| `slug` | Application slug (apps only) |

The `reason` attribute and raw `unavailable_entities` list are included only
when **Expose detailed names and error messages** is enabled. With details
disabled, raw reasons are omitted from binary-sensor attributes and set to
`null` in event and global problem-sensor payloads. Operational metadata such
as provider, source, and device links remains available. Automatically generated
entity IDs may change to neutral IDs on upgrade; custom IDs and names are kept.

### Sensor

- `sensor.sentinel_problems` — total number of unhealthy items across all providers

  Its `problems` attribute contains as many problem details as fit within a Recorder-safe
  serialized size budget. `problems_total` always contains the complete count, while
  `problems_truncated` indicates that some details could not be included. With detailed
  information enabled, an oversized `reason` is shortened and marked with
  `reason_truncated: true`. With the default privacy setting, reasons are `null`.

---

## Events

When an item changes health state, Sentinel fires `sentinel_item_changed`:

This event payload is Sentinel's user-facing integration contract. Existing field
names, types, and meanings should remain stable as far as reasonably possible so
that automations can continue to consume the event. New fields may be added over
time. Sentinel's internal coordinator, `hass.data["sentinel"]`, and the
`sentinel_update` dispatcher signal are implementation details and are not stable
public interfaces.

The `sentinel.check` service re-fires this event for all currently unhealthy
monitored items across all providers. The `fire_events` option controls whether
the public event is emitted. When it is disabled, consumers should not rely on
Sentinel's internal data as a compatibility fallback.

```yaml
event_type: sentinel_item_changed
data:
  item_id: "abc123..."
  provider: "integrations"        # "integrations", "devices", or "apps" (applications)
  item_type: "integration"        # "integration", "device", or "addon" (application)
  name: "netatmo"                  # Neutral by default; full title with privacy opt-in
  domain: "netatmo"
  source: "NETATMO"
  healthy: false
  state: "setup_error"
  severity: "error"
  reason: null                      # Raw Home Assistant error with privacy opt-in only
  failure_count: 3
  since: "2026-05-06T11:00:00+00:00"
```

`since` is serialized as an ISO 8601 timestamp. Sentinel creates timestamps as
timezone-aware UTC values.

By default, `name` is neutral (`integration domain`, `Device <id>`, or app slug)
and `reason` is `null`. Enabling the **Expose detailed names and error messages**
option restores Home Assistant-provided config-entry titles and raw error text
in entity names/attributes, events, and the global problem sensor. This changes
the public event values but not their field names or types. See the prominent
privacy warning at the top of this README before opting in.

### Example automation: notify on problem

```yaml
automation:
  alias: "Sentinel - Alert on problem"
  trigger:
    - platform: event
      event_type: sentinel_item_changed
  condition:
    - condition: template
      value_template: "{{ not trigger.event.data.healthy }}"
  action:
    - action: notify.mobile_app_your_phone
      data:
        title: "{{ trigger.event.data.name }} ({{ trigger.event.data.domain }}) - {{ trigger.event.data.item_type }} problem"
        message: >
          {{ trigger.event.data.state | replace('_', ' ') }}
          {%- if trigger.event.data.reason %} - {{ trigger.event.data.reason }}{% endif %}
```

### Example automation: persistent notification (recommended)

```yaml
alias: "Sentinel - Persistent notification"
triggers:
  - trigger: event
    event_type: sentinel_item_changed
actions:
  - if:
      - condition: template
        value_template: >
          {{ trigger.event.data.healthy == false
             and trigger.event.data.severity != 'ok' }}
    then:
      - action: persistent_notification.create
        data:
          title: >
            {{ trigger.event.data.name }} ({{ trigger.event.data.domain }}) problem
          message: >
            **State:** {{ trigger.event.data.state | replace('_', ' ') }}
            {%- if trigger.event.data.reason %} - {{ trigger.event.data.reason }}{% endif %}
            {%- if trigger.event.data.failure_count | int > 1 %} ({{ trigger.event.data.failure_count }}x){% endif %}
          notification_id: "sentinel_{{ trigger.event.data.item_id }}"
    else:
      - action: persistent_notification.dismiss
        data:
          notification_id: "sentinel_{{ trigger.event.data.item_id }}"
mode: parallel
max: 10
```

---

## HA Labels

Sentinel automatically assigns HA labels to all its `binary_sensor` entities when they are created.

| Internal label ID | Displayed name | Entities |
|---|---|---|
| `sentinel` | Sentinel | All Sentinel binary_sensor entities |
| `sentinel_integration` | Sentinel Integration | Integration health entities only |
| `sentinel_device` | Sentinel Device | Device health entities only |
| `sentinel_app` | Sentinel App | Application health entities only |

Home Assistant has a separate internal label ID and user-facing displayed name.
Automations must use the internal ID, for example `label_entities('sentinel_device')`.
The displayed name may contain spaces, capitalization, or be customized in the Home
Assistant UI without changing the ID used by automations.

Labels are useful for organizing entities in the HA UI, filtering in dashboards, and grouping in conditions:

```yaml
# In a condition - check if any device sensor is on
condition: template
value_template: >
  {{ label_entities('sentinel_device') | select('is_state', 'on') | list | count > 0 }}
```

> **Note:** `label_entities()` cannot be used in `entity_id` of a `state` trigger - HA does not support templates there. Use the `sentinel_item_changed` event trigger for per-item automation logic.

### Example automation: notify with delay using HA labels (recommended)

```yaml
automation:
  alias: "Sentinel - Persistent notification"
  triggers:
    - trigger: state
      entity_id: label_entities('sentinel_device')
      to: "on"
      for:
        minutes: 1
      id: problem_device
    - trigger: state
      entity_id: label_entities('sentinel_integration')
      to: "on"
      id: problem_integration
    - trigger: state
      entity_id: label_entities('sentinel_app')
      to: "on"
      id: problem_app
    - trigger: state
      entity_id: label_entities('sentinel')
      to: "off"
      id: resolved
  actions:
    - if:
        - condition: trigger
          id:
            - problem_device
            - problem_integration
            - problem_app
      then:
        - action: persistent_notification.create
          data:
            title: "{{ trigger.to_state.attributes.friendly_name }} problem"
            message: >
              **State:** {{ trigger.to_state.attributes.state | replace('_', ' ') }}
              {%- if trigger.to_state.attributes.reason %} - {{ trigger.to_state.attributes.reason }}{% endif %}
              {%- if trigger.to_state.attributes.failure_count | int > 1 %} ({{ trigger.to_state.attributes.failure_count }}x){% endif %}
            notification_id: "{{ trigger.to_state.entity_id }}"
      else:
        - action: persistent_notification.dismiss
          data:
            notification_id: "{{ trigger.to_state.entity_id }}"
  mode: parallel
  max: 10
```

> **Note:** The `for: minutes: 1` delay on devices avoids spurious alerts for transient `unavailable` states (e.g. Z-Wave locks, cameras). Integrations trigger immediately - the grace period in Sentinel already handles startup noise.

### Example automation: notify with delay (event-based, without labels)

```yaml
automation:
  alias: "Sentinel - Alert on problem (with delay)"
  trigger:
    - platform: event
      event_type: sentinel_item_changed
  condition:
    - condition: template
      value_template: "{{ not trigger.event.data.healthy }}"
  action:
    - variables:
        item_sensor: >-
          binary_sensor.sentinel_{{ trigger.event.data.name | slugify }}_{{
          trigger.event.data.domain }}
    - delay: "00:01:00"
    - condition: template
      value_template: "{{ is_state(item_sensor, 'on') }}"
    - action: notify.mobile_app_your_phone
      data:
        title: "{{ trigger.event.data.name }} ({{ trigger.event.data.domain }}) - {{ trigger.event.data.item_type }} problem"
        message: >
          {{ trigger.event.data.state | replace('_', ' ') }}
          {%- if trigger.event.data.reason %} - {{ trigger.event.data.reason }}{% endif %}
  mode: parallel
```

---

## Actions

### `sentinel.reload_item`

Reload a broken integration or restart an application (add-on). This action is
**restricted to Home Assistant administrators**.

```yaml
action: sentinel.reload_item
data:
  item_id: "<config_entry_id or addon_slug>"
```

### `sentinel.reset_failure_count`

Reset the failure counter for an item.

```yaml
action: sentinel.reset_failure_count
data:
  item_id: "<config_entry_id>"
```

### `sentinel.check`

Re-fire events for all currently unhealthy items (useful to trigger automations on demand).

```yaml
action: sentinel.check
```

### `sentinel.purge`

Remove all Sentinel entities from the registry. Restart HA after calling this to recreate them cleanly.

```yaml
action: sentinel.purge
```

---

## Dashboard cards

Sentinel includes three dashboard cards. **No separate HACS installation or
manual JavaScript resource is required**, in either storage or YAML dashboards.
After configuring Sentinel, refresh your browser, edit a dashboard and choose
**Add card** → **Sentinel — Integrations**, **Sentinel — Devices** or **Sentinel — Apps**.
The picker names and descriptions are also available in French.
Nothing is added to your dashboards automatically; monitoring works without cards.

For a YAML dashboard, use the following card types:

```yaml
# Integrations card
type: custom:ha-sentinel-card

# Devices card
type: custom:ha-sentinel-devices-card

# Apps card (Home Assistant OS or Supervised)
type: custom:ha-sentinel-apps-card
```

All cards support `title` (optional), `show_ok` (default `false`) and `max_items`
(default `10`; `0` means unlimited). The devices card also supports
`group_by_source` (default `true`). Names and error details follow Sentinel's
privacy option: the cards do not query private configuration-entry data.
Problem totals include errors and warnings. An empty provider is displayed as
**No monitored items**, rather than a healthy status. Unknown or unavailable
Sentinel sensors are displayed as **Monitoring unavailable**, even when
`show_ok` is disabled, and are not counted as known integration/device/app problems.

### Existing standalone card installations

The card types and configuration remain compatible with
[lovelace-ha-sentinel](https://github.com/GuiPoM/lovelace-ha-sentinel).
If a known standalone resource is present, Sentinel leaves it unchanged and
does not load its bundled copy. To switch to the bundled cards:

1. Remove the standalone Sentinel Card installation from HACS and its resource
   from **Settings → Dashboards → Resources** (or your YAML resource list).
2. If installed manually, remove its URL from `frontend.extra_module_url` too.
3. Reload the Sentinel integration and hard-refresh your browser.

Existing dashboard cards do not need to be recreated. Custom resource URLs that
Sentinel cannot recognize must also be removed to avoid loading two versions.

---

## Severity levels

| State | Severity | Meaning |
|---|---|---|
| `loaded` / `started` / `ok` | `ok` | Running normally |
| `setup_retry` / `stopped`* | `warning` | May recover on its own |
| `not_loaded`** | `warning` | Integration should be running but isn't |
| `setup_error` / `error` | `error` | Needs attention |
| `migration_error` | `error` | Migration failed |
| `failed_unload` | `error` | Could not unload cleanly |
| `unavailable` | `error` | Device entity unavailable |
| `unknown` | `warning` | Application in unknown state |

*`stopped` only reported as warning if `watch_stopped_addons` is enabled.

**`not_loaded` without `disabled_by` - integration is not intentionally disabled.

---

## License

MIT - (c) 2026 GuiPoM

See [CHANGELOG.md](CHANGELOG.md) for version history and upgrade notes.
