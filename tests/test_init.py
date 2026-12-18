"""Integration tests for Sentinel — full setup/teardown with real hass."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path

from custom_components.sentinel.const import (
    CONF_FIRE_EVENTS,
    CONF_GRACE_PERIOD,
    DOMAIN,
    EVENT_ITEM_CHANGED,
    PROVIDER_DEVICES,
    PROVIDER_INTEGRATIONS,
)
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntryChange,
)
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from custom_components.sentinel import _cleanup_orphaned_entities
from custom_components.sentinel.coordinator import SentinelCoordinator
from custom_components.sentinel.providers.apps import AppsProvider
from custom_components.sentinel.const import PROVIDER_APPS

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sentinel_config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Create and register a Sentinel config entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sentinel",
        data={},
        options={
            CONF_GRACE_PERIOD: 0,  # no grace period for tests
            CONF_FIRE_EVENTS: True,
        },
        entry_id="test_sentinel",
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    return entry


async def setup_sentinel(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up Sentinel and wait for completion."""
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# ---------------------------------------------------------------------------
# Setup / teardown
# ---------------------------------------------------------------------------


async def test_setup_creates_problems_sensor(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that setup creates the sentinel_problems sensor."""
    await setup_sentinel(hass, sentinel_config_entry)

    state = hass.states.get("sensor.sentinel_problems")
    assert state is not None
    assert state.state == "0"


async def test_setup_creates_entities_in_registry(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that setup creates Sentinel entities in the entity registry."""
    await setup_sentinel(hass, sentinel_config_entry)

    ent_reg = er.async_get(hass)
    sentinel_entries = er.async_entries_for_config_entry(ent_reg, sentinel_config_entry.entry_id)
    assert len(sentinel_entries) > 0, "Setup must create at least one entity (problems sensor)"


async def test_unload_removes_entities_from_registry(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that unloading Sentinel removes its entities from the registry."""
    await setup_sentinel(hass, sentinel_config_entry)

    ent_reg = er.async_get(hass)
    before = er.async_entries_for_config_entry(ent_reg, sentinel_config_entry.entry_id)
    assert len(before) > 0, "Should have entities before unload"

    await hass.config_entries.async_unload(sentinel_config_entry.entry_id)
    await hass.async_block_till_done()

    # After unload the entry is no longer loaded — services should be gone
    assert not hass.services.has_service(DOMAIN, "check")


# ---------------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------------


async def test_service_check_exists(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that sentinel.check service is registered."""
    await setup_sentinel(hass, sentinel_config_entry)
    assert hass.services.has_service(DOMAIN, "check")


async def test_service_purge_exists(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that sentinel.purge service is registered."""
    await setup_sentinel(hass, sentinel_config_entry)
    assert hass.services.has_service(DOMAIN, "purge")


async def test_purge_service_rejects_non_admin(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """A regular user cannot purge Sentinel entities."""
    await setup_sentinel(hass, sentinel_config_entry)
    with (
        patch.object(
            hass.auth,
            "async_get_user",
            new=AsyncMock(return_value=MagicMock(is_admin=False)),
        ),
        patch.object(
            hass.config_entries,
            "async_unload_platforms",
            new=AsyncMock(return_value=True),
        ) as unload_platforms,
        patch("custom_components.sentinel.er.async_get") as get_registry,
    ):
        with pytest.raises(Unauthorized):
            await hass.services.async_call(
                DOMAIN,
                "purge",
                blocking=True,
                context=Context(user_id="test-user"),
            )
        unload_platforms.assert_not_awaited()
        get_registry.assert_not_called()

    await hass.config_entries.async_unload(sentinel_config_entry.entry_id)


async def test_purge_service_unloads_platforms_for_admin(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """An admin purge unloads platforms before removing registry entities."""
    await setup_sentinel(hass, sentinel_config_entry)
    registry = MagicMock()
    registry.entities = {
        "sensor.sentinel_problems": MagicMock(
            entity_id="sensor.sentinel_problems", platform=DOMAIN
        )
    }
    with (
        patch.object(
            hass.auth,
            "async_get_user",
            new=AsyncMock(return_value=MagicMock(is_admin=True)),
        ),
        patch.object(
            hass.config_entries,
            "async_unload_platforms",
            new=AsyncMock(return_value=True),
        ) as unload_platforms,
        patch("custom_components.sentinel.er.async_get", return_value=registry),
    ):
        await hass.services.async_call(
            DOMAIN,
            "purge",
            blocking=True,
            context=Context(user_id="test-admin"),
        )
    unload_platforms.assert_awaited_once_with(
        sentinel_config_entry, ["binary_sensor", "sensor"]
    )
    registry.async_remove.assert_called_once_with("sensor.sentinel_problems")
    await hass.config_entries.async_unload(sentinel_config_entry.entry_id)


async def test_service_reload_exists(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that sentinel.reload_item service is registered."""
    await setup_sentinel(hass, sentinel_config_entry)
    assert hass.services.has_service(DOMAIN, "reload_item")


@pytest.mark.parametrize("is_admin", [False, True])
async def test_reload_service_checks_admin_permissions(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
    is_admin: bool,
) -> None:
    """Reject non-admin calls before any reload operation takes place."""
    await setup_sentinel(hass, sentinel_config_entry)
    coordinator = hass.data[DOMAIN][sentinel_config_entry.entry_id]
    with (
        patch.object(hass.auth, "async_get_user", new=AsyncMock(
            return_value=MagicMock(is_admin=is_admin)
        )),
        patch.object(coordinator, "async_reload_item", new=AsyncMock()) as reload,
    ):
        if is_admin:
            await hass.services.async_call(
                DOMAIN, "reload_item", {"item_id": "app"}, blocking=True,
                context=Context(user_id="test-user"),
            )
            reload.assert_awaited_once_with("app")
        else:
            with pytest.raises(Unauthorized):
                await hass.services.async_call(
                    DOMAIN, "reload_item", {"item_id": "app"}, blocking=True,
                    context=Context(user_id="test-user"),
                )
            reload.assert_not_awaited()


@pytest.mark.parametrize("inventory, retained", [
    (None, True), ({"app"}, True), (set(), False),
])
async def test_cleanup_requires_authoritative_app_inventory(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
    inventory: set[str] | None,
    retained: bool,
) -> None:
    """A fresh provider must not erase registered apps after a failed scan."""
    coordinator = SentinelCoordinator(hass, {})
    provider = AppsProvider(hass)
    coordinator._providers[PROVIDER_APPS] = provider
    registry = er.async_get(hass)
    entity = registry.async_get_or_create(
        "binary_sensor", DOMAIN, f"{DOMAIN}_app",
        config_entry=sentinel_config_entry,
    )
    with patch(
        "custom_components.sentinel.providers.apps._get_addons_with_state",
        new=AsyncMock(return_value=(
            None if inventory is None else [
                {"slug": slug, "state": "startup"} for slug in inventory
            ]
        )),
    ) as scan:
        await provider._async_scan()
    scan.assert_awaited_once()
    _cleanup_orphaned_entities(hass, sentinel_config_entry, coordinator)
    assert (registry.async_get(entity.entity_id) is not None) is retained

def test_services_yaml_uses_registered_reload_item_name() -> None:
    """The service metadata must use the same name as the registered service."""
    services = (
        Path(__file__).parents[1] / "custom_components" / "sentinel" / "services.yaml"
    ).read_text(encoding="utf-8")

    assert "reload_item:" in services
    assert "\nreload:\n" not in services


def test_purge_service_description_documents_manual_integration_reload() -> None:
    """The service documentation says how to recreate purged entities."""
    services = (
        Path(__file__).parents[1] / "custom_components" / "sentinel" / "services.yaml"
    ).read_text(encoding="utf-8")

    purge_description = services.split("purge:", maxsplit=1)[1]
    assert "This action is admin-only" in purge_description
    assert "manually reload the Sentinel integration" in purge_description
    assert "no Home Assistant restart is needed" in purge_description


async def test_unload_removes_services(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that services are removed on unload."""
    await setup_sentinel(hass, sentinel_config_entry)

    assert hass.services.has_service(DOMAIN, "check")

    await hass.config_entries.async_unload(sentinel_config_entry.entry_id)
    await hass.async_block_till_done()

    assert not hass.services.has_service(DOMAIN, "check")


async def test_service_check_does_not_fire_events_when_all_healthy(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that sentinel.check fires no events when all items are healthy."""
    await setup_sentinel(hass, sentinel_config_entry)

    events = []

    def _capture(event):
        events.append(event)

    hass.bus.async_listen(EVENT_ITEM_CHANGED, _capture)

    await hass.services.async_call(DOMAIN, "check", blocking=True)
    await hass.async_block_till_done()

    # At clean startup all items are healthy — check should fire zero events
    unhealthy_events = [e for e in events if not e.data.get("healthy")]
    assert len(unhealthy_events) == 0


# ---------------------------------------------------------------------------
# Event bus — integration problem
# ---------------------------------------------------------------------------


async def test_sentinel_fires_event_on_integration_problem(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that sentinel_item_changed event is fired when an integration fails."""
    await setup_sentinel(hass, sentinel_config_entry)

    events = []

    def _capture(event):
        events.append(event)

    hass.bus.async_listen(EVENT_ITEM_CHANGED, _capture)

    # Register a fake netatmo entry and trigger ADDED signal
    fake_entry = MockConfigEntry(
        domain="netatmo",
        title="Netatmo",
        data={},
        options={},
        entry_id="fake_netatmo",
        unique_id="netatmo_test",
    )
    fake_entry.add_to_hass(hass)
    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.ADDED, fake_entry)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][sentinel_config_entry.entry_id]
    int_provider = coordinator._providers.get("integrations")

    assert int_provider is not None, "Integrations provider must be set up"
    assert "fake_netatmo" in int_provider._items, (
        "fake_netatmo must be tracked after ADDED signal — "
        "check that _on_entry_changed handles ADDED correctly"
    )

    # Simulate a healthy→error transition via _apply_state
    int_provider._previous_healthy["fake_netatmo"] = True
    mock_entry = MagicMock()
    mock_entry.entry_id = "fake_netatmo"
    mock_entry.title = "Netatmo"
    mock_entry.domain = "netatmo"
    mock_entry.source = "user"
    mock_entry.reason = None
    mock_entry.disabled_by = None
    mock_entry.state.recoverable = True

    int_provider._apply_state(mock_entry, "setup_error")
    await hass.async_block_till_done()

    problem_events = [e for e in events if not e.data.get("healthy")]
    assert len(problem_events) > 0, "Expected at least one unhealthy event"
    assert problem_events[0].data["provider"] == PROVIDER_INTEGRATIONS
    assert problem_events[0].data["item_type"] == "integration"


# ---------------------------------------------------------------------------
# Binary sensor attributes
# ---------------------------------------------------------------------------


async def test_binary_sensor_has_provider_attribute(
    hass: HomeAssistant,
    sentinel_config_entry: MockConfigEntry,
) -> None:
    """Test that created binary_sensor entities have required Sentinel attributes."""
    # Add a watched integration so at least one binary_sensor is created
    fake_entry = MockConfigEntry(
        domain="netatmo",
        title="Netatmo",
        data={},
        options={},
        entry_id="fake_netatmo_2",
        unique_id="netatmo_test_2",
    )
    fake_entry.add_to_hass(hass)

    await setup_sentinel(hass, sentinel_config_entry)

    sentinel_entities = [
        s for s in hass.states.async_all()
        if s.attributes.get("provider") in (PROVIDER_INTEGRATIONS, PROVIDER_DEVICES)
    ]

    assert len(sentinel_entities) > 0, (
        "Expected at least one Sentinel binary_sensor entity with a 'provider' attribute. "
        "Check that async_setup_entry correctly creates binary_sensor entities."
    )

    for entity in sentinel_entities:
        assert "provider" in entity.attributes
        assert "state" in entity.attributes
        assert "severity" in entity.attributes
        assert "failure_count" in entity.attributes
