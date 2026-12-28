"""Domain models for the Event Registration and Check-in System.

Classes and responsibilities:
- Event: represents an event with a unique identifier, title and positive capacity.
- Participant: represents a person who can register for and check in to events.
- Registration: composition linking one Event and one Participant.
- CheckIn: composition linking one Event and one Participant's attendance check-in.

All models validate identifiers and required values in constructors/setters and
raise ValueError on invalid data.
"""


def _require_text(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _validate_capacity(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Capacity must be an integer")
    if value <= 0:
        raise ValueError("Capacity must be a positive integer greater than 0")
    return value


class Event:
    """Domain object representing an event with immutable ID and editable title/capacity."""

    def __init__(self, event_id: str, title: str, capacity: int):
        self._event_id = _require_text(event_id, "Event ID")
        self.title = title
        self.capacity = capacity

    @property
    def event_id(self) -> str:
        return self._event_id

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value: str):
        self._title = _require_text(value, "Event title")

    @property
    def capacity(self) -> int:
        return self._capacity

    @capacity.setter
    def capacity(self, value: int):
        self._capacity = _validate_capacity(value)

    def __repr__(self):
        return f"Event({self.event_id}, {self.title}, cap={self.capacity})"


class Participant:
    """Domain object representing a participant with immutable ID and validated name."""

    def __init__(self, participant_id: str, name: str):
        self._participant_id = _require_text(participant_id, "Participant ID")
        self.name = name

    @property
    def participant_id(self) -> str:
        return self._participant_id

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str):
        self._name = _require_text(value, "Participant name")

    def __repr__(self):
        return f"Participant({self.participant_id}, {self.name})"


class Registration:
    """Composition of an Event and a Participant representing an active registration."""

    def __init__(self, event: Event, participant: Participant):
        if not isinstance(event, Event):
            raise ValueError("Registration requires a valid Event")
        if not isinstance(participant, Participant):
            raise ValueError("Registration requires a valid Participant")
        self._event = event
        self._participant = participant

    @property
    def event(self) -> Event:
        return self._event

    @property
    def participant(self) -> Participant:
        return self._participant

    def __repr__(self):
        return f"Registration({self.event.event_id}, {self.participant.participant_id})"


class CheckIn:
    """Composition of an Event and a Participant representing a recorded check-in."""

    def __init__(self, event: Event, participant: Participant):
        if not isinstance(event, Event):
            raise ValueError("CheckIn requires a valid Event")
        if not isinstance(participant, Participant):
            raise ValueError("CheckIn requires a valid Participant")
        self._event = event
        self._participant = participant

    @property
    def event(self) -> Event:
        return self._event

    @property
    def participant(self) -> Participant:
        return self._participant

    def __repr__(self):
        return f"CheckIn({self.event.event_id}, {self.participant.participant_id})"
