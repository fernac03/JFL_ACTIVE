"""Support for JFL Active alarm control panels. """
from __future__ import annotations

import voluptuous as vol
import logging
from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_CODE,
 )
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_platform
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_ALT_NIGHT_MODE,
    CONF_AUTO_BYPASS,
    CONF_PARTITION,
    CONF_MODELO,
    CONF_CODE_REQUIRED,
    CONF_CODE_ARM_REQUIRED,
    DATA_AD,
    DEFAULT_ARM_OPTIONS,
    DOMAIN,
    CONF_MODELO,
    OPTIONS_ARM,
    SIGNAL_PANEL_MESSAGE,
)
_LOGGER = logging.getLogger(__name__)
SERVICE_ALARM_TOGGLE_CHIME = "alarm_toggle_chime"
SERVICE_ALARM_TOGGLE_FENCE = "alarm_toggle_fence"

SERVICE_ALARM_KEYPRESS = "alarm_keypress"
ATTR_KEYPRESS = "keypress"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up for JFL Active alarm panels."""
    options = entry.options
    arm_options = options.get(OPTIONS_ARM, DEFAULT_ARM_OPTIONS)
    client = hass.data[DOMAIN][entry.entry_id][DATA_AD]

    entity = AlarmDecoderAlarmPanel(
        client=client,
        auto_bypass=arm_options[CONF_AUTO_BYPASS],
        code_arm_required=arm_options[CONF_CODE_ARM_REQUIRED],
        code_required=arm_options[CONF_CODE_REQUIRED],
        alt_night_mode=arm_options[CONF_ALT_NIGHT_MODE],
    )
    entity_p1 = JflPartitionAlarmPanel(
        client, 1, arm_options[CONF_CODE_ARM_REQUIRED], arm_options[CONF_CODE_REQUIRED]
    )
    entity_p2 = JflPartitionAlarmPanel(
        client, 2, arm_options[CONF_CODE_ARM_REQUIRED], arm_options[CONF_CODE_REQUIRED]
    )
    async_add_entities([entity, entity_p1, entity_p2])

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_ALARM_TOGGLE_CHIME,
        {
            vol.Required(ATTR_CODE): cv.string,
        },
        "alarm_toggle_chime",
    )
    platform.async_register_entity_service(
        SERVICE_ALARM_TOGGLE_FENCE,
        {
            vol.Required(ATTR_CODE): cv.string,
        },
        "alarm_toggle_fence",
    )
    platform.async_register_entity_service(
        SERVICE_ALARM_KEYPRESS,
        {
            vol.Required(ATTR_KEYPRESS): cv.string,
        },
        "alarm_keypress",
    )
    


class AlarmDecoderAlarmPanel(AlarmControlPanelEntity):
    """Representation of an JFL Active alarm panel."""

    _attr_name = "Alarm Panel"
    _attr_should_poll = False
    _attr_code_format = CodeFormat.NUMBER
    _attr_supported_features = (
        AlarmControlPanelEntityFeature.ARM_HOME
        | AlarmControlPanelEntityFeature.ARM_AWAY
        | AlarmControlPanelEntityFeature.ARM_NIGHT
    )
            
    def __init__(self, client, auto_bypass, code_arm_required, alt_night_mode,code_required):
        """Initialize the alarm panel."""
        self._client = client
        self._code = code_required
        self._auto_bypass = auto_bypass
        self._attr_code_arm_required = code_arm_required
        self._alt_night_mode = alt_night_mode
        self.CONF_PARTITION = False

    async def async_added_to_hass(self) -> None:
        """Register callbacks."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_PANEL_MESSAGE, self._message_callback
            )
        )

    def _message_callback(self, message):
        """Handle received messages."""
        if message.alarm_sounding or message.fire_alarm:
           self._attr_alarm_state = AlarmControlPanelState.TRIGGERED
        elif message.armed_away:
           self._attr_alarm_state = AlarmControlPanelState.ARMED_AWAY
           #_LOGGER.warn("mensagem armed_AWAY")
        elif message.armed_home:
           self._attr_alarm_state = AlarmControlPanelState.ARMED_HOME
           #_LOGGER.warn("mensagem armed_home")
        elif message.armed_night:
           self._attr_alarm_state = AlarmControlPanelState.ARMED_NIGHT
           #_LOGGER.warn("mensagem armed_night")
        else:
           self._attr_alarm_state = AlarmControlPanelState.DISARMED
           #_LOGGER.warn("mensagem disarmed")
        if message.CONF_PARTITION:
           #_LOGGER.warn("Recebido conf_partition =  %s",message.CONF_PARTITION)
           self.CONF_PARTITION = True
        else: 
           #_LOGGER.warn("nao Recebido conf_partition =  %s",message.CONF_PARTITION)
           self.CONF_PARTITION = False
           
        self._attr_extra_state_attributes = {
            "particao": message.CONF_PARTITION,
            "ac_power": message.ac_power,
            "alarm_event_occurred": message.alarm_event_occurred,
            "backlight_on": message.backlight_on,
            "battery_low": message.battery_low,
            "check_zone": message.check_zone,
            "chime": message.chime_on,
            "entry_delay_off": message.entry_delay_off,
            "programming_mode": message.programming_mode,
            "ready": message.ready,
            "zone_bypassed": message.zone_bypassed,
        }
        self.schedule_update_ha_state()
    def checksum(self,dados):
        checksum = 0
        for n in dados:
           checksum ^= n

        return checksum
    def alarm_disarm(self, code: str | None = None) -> None:
        """Send disarm command."""
        if not self._validate_code(code, AlarmControlPanelState.DISARMED):
            return
        #_LOGGER.warn("Desarme quantas Particoes  %s",self.CONF_PARTITION)
        if self.CONF_PARTITION:
           #message = b'\xb3\x36\x02\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x4f\x01'
           check = self.checksum(message)
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))
           #message = b'\xB3\x36\x02\x02\x00\x00\x00'
           message = b'\x7b\6\x01\x4f\x02'
           check = self.checksum(message)
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))
        else:
           #message = b'\xb3\x36\x02\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x4f\x01'
           check = self.checksum(message)
           #self._attr_state = AlarmControlPanelState.DISARMED
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))

    def alarm_arm_away(self, code: str | None = None) -> None:
        """Send arm away command."""
        if self.code_arm_required and not self._validate_code(code, AlarmControlPanelState.ARMED_AWAY):
            return
        #_LOGGER.warn("arme away quantas Particoes  %s",self.CONF_PARTITION)
        if self.CONF_PARTITION:
           #message = b'\xb3\x36\x01\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x4e\x01'
           check = self.checksum(message)
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))
           #message = b'\xb3\x36\x01\x02\x00\x00\x00'
           message = b'\x7b\6\x01\x4e\x02'
           check = self.checksum(message)
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))
           #self._attr_state = AlarmControlPanelState.ARMED_AWAY
        else:
           _LOGGER.warn("enviando arme away")
           #message = b'\xb3\x36\x01\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x4e\x01'
           check = self.checksum(message)
           #self._attr_state = AlarmControlPanelState.ARMED_AWAY
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))

    def alarm_arm_home(self, code: str | None = None) -> None:
        """Send arm home command."""
        if self.code_arm_required and not self._validate_code(code, AlarmControlPanelState.ARMED_HOME):
            return
        #_LOGGER.warn("arme home quantas Particoes  %s",self.CONF_PARTITION)    
        if self.CONF_PARTITION:
           #message = b'\xb3\x36\x01\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x53\x01'
           check = self.checksum(message)
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))
        else:
           _LOGGER.warn("enviando arme home")
           #message = b'\xb3\x36\x01\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x53\x01'
           check = self.checksum(message)
           #self._attr_state = AlarmControlPanelState.ARMED_HOME
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))


    def alarm_arm_night(self, code: str | None = None) -> None:
        """Send arm night command."""
        if self.code_arm_required and not self._validate_code(code, AlarmControlPanelState.ARMED_NIGHT):
            return
        # _LOGGER.warn("arme night quantas Particoes  %s",self.CONF_PARTITION)
        if self.CONF_PARTITION:
           #message = b'\xb3\x36\x01\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x4e\x01'
           check = self.checksum(message)
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))
           #message = b'\xb3\x36\x01\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x4e\x02'
           check = self.checksum(message)
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))
        else:
           _LOGGER.warn("enviando arme night")
           #message = b'\xb3\x36\x01\x01\x00\x00\x00'
           message = b'\x7b\6\x01\x4e\x01'
           check = self.checksum(message)
           #self._attr_state = AlarmControlPanelState.ARMED_NIGHT
           message += check.to_bytes(1,'big')
           self._client.put(bytes(message))


    def alarm_toggle_chime(self, code=None):
        """Send toggle chime command."""
        if code:
            self._client.send(f"{code!s}9")
    def alarm_toggle_fence(self, code=None):
        """Send toggle fence command."""
        if code:
           if self.eletrificador:
              _LOGGER.warn("enviando arme da Cerca")
              message = b'\x7b\6\x01\x4f\x63'
              check = self.checksum(message)
              self.eletrificador=True
              message += check.to_bytes(1,'big')
              self._client.put(bytes(message))
           else:
              _LOGGER.warn("enviando arme da Cerca")
              message = b'\x7b\6\x01\x4e\x63'
              check = self.checksum(message)
              self.eletrificador=False
              message += check.to_bytes(1,'big')
              self._client.put(bytes(message))
        
    def alarm_keypress(self, keypress):
        """Send a raw frame, given in hex. The XOR checksum is appended here."""
        try:
            message = bytes.fromhex(keypress)
        except ValueError as err:
            raise ServiceValidationError(
                f"keypress must be a frame in hex, got {keypress!r}"
            ) from err
        if message:
            self._client.put(message + self.checksum(message).to_bytes(1, "big"))
            
    def _validate_code(self, code, state):
        """Validate given code."""
        if self._code is None:
            return True
        if isinstance(self._code, str):
            alarm_code = self._code
        else:
            alarm_code = self._code.render(
                parse_result=False, from_state=self._state, to_state=state
            )
        check = not alarm_code or code == alarm_code
        if not check:
            _LOGGER.warn("Invalid code given for %s", state)
        return check


class JflPartitionAlarmPanel(AlarmControlPanelEntity):
    """Representation of a single JFL Active partition (arm/disarm only).

    JFL Active panels with more than one partition let each partition be
    armed/disarmed independently, but the original AlarmDecoderAlarmPanel
    entity only exposes a single, global armed state for the whole panel.
    This entity sends commands scoped to one partition (target byte =
    partition number) and reads that partition's own status from
    message.partition_status (see the accompanying __init__.py fix that
    makes setPartitionStatus() actually store per-partition state).
    """

    _attr_should_poll = False
    _attr_code_format = CodeFormat.NUMBER
    _attr_supported_features = (
        AlarmControlPanelEntityFeature.ARM_HOME
        | AlarmControlPanelEntityFeature.ARM_AWAY
    )

    def __init__(self, client, partition_number, code_arm_required, code_required):
        """Initialize the partition alarm panel."""
        self._client = client
        self._partition_number = partition_number
        self._code = code_required
        self._attr_code_arm_required = code_arm_required
        self._attr_name = f"Alarme Particao {partition_number}"
        self._attr_unique_id = f"JFLActive_PARTITION_{partition_number}"

    async def async_added_to_hass(self) -> None:
        """Register callbacks."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_PANEL_MESSAGE, self._message_callback
            )
        )

    def _message_callback(self, message):
        """Handle received messages using this partition's own status."""
        state = message.partition_status.get(self._partition_number)
        if state is None:
            return
        self._attr_alarm_state = state
        self.schedule_update_ha_state()

    def checksum(self, dados):
        checksum = 0
        for n in dados:
            checksum ^= n
        return checksum

    def _send(self, cmd):
        message = bytes([0x06, 0x01, cmd, self._partition_number])
        check = self.checksum(bytes([0x7B]) + message)
        self._client.put(bytes([0x7B]) + message + check.to_bytes(1, "big"))

    def alarm_disarm(self, code: str | None = None) -> None:
        """Send disarm command for this partition."""
        if not self._validate_code(code, AlarmControlPanelState.DISARMED):
            return
        self._send(0x4F)

    def alarm_arm_away(self, code: str | None = None) -> None:
        """Send arm away command for this partition."""
        if self.code_arm_required and not self._validate_code(code, AlarmControlPanelState.ARMED_AWAY):
            return
        self._send(0x4E)

    def alarm_arm_home(self, code: str | None = None) -> None:
        """Send arm home command for this partition."""
        if self.code_arm_required and not self._validate_code(code, AlarmControlPanelState.ARMED_HOME):
            return
        self._send(0x53)

    def _validate_code(self, code, state):
        """Validate given code."""
        if self._code is None:
            return True
        if isinstance(self._code, str):
            alarm_code = self._code
        else:
            alarm_code = self._code.render(
                parse_result=False, from_state=self._state, to_state=state
            )
        check = not alarm_code or code == alarm_code
        if not check:
            _LOGGER.warn("Invalid code given for %s", state)
        return check
