import re
from datetime import datetime, timedelta, timezone as dt_timezone
from functools import reduce

from django.utils.timezone import (
    get_default_timezone, is_naive, localtime, make_aware
)
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers


class MetadataField(serializers.JSONField):
    """
    JSON field for metadata serialization.
    """

    def to_internal_value(self, data):
        data = super().to_internal_value(data)

        if data is None or not isinstance(data, dict):
            raise serializers.ValidationError(
                _('Invalid metadata. Must be a valid object.')
            )

        def _validate(obj):
            if not isinstance(obj, dict):
                return

            for k, v in obj.items():
                if (not re.match(r"^[a-zA-Z0-9\_]+$", k) or "__" in k):
                    raise serializers.ValidationError(
                        _("Invalid metadata key. May only contain alphanumeric"
                          " characters, numbers and single underscores.")
                    )
                _validate(v)

        _validate(data)

        return data


class TimestampField(serializers.IntegerField):
    """
    Timestamp field for datetime serialization.

    Converts with integer math, so a timestamp read and sent back is the same
    value. `multiplier` is the number of units in a second: 1000 (the default)
    for milliseconds, 1 for seconds.
    """

    EPOCH = datetime(1970, 1, 1, tzinfo=dt_timezone.utc)

    default_error_messages = {
        'invalid': _("Incorrect date format, must be a valid millisecond"
                     " timestamp.")
    }

    def __init__(self, *args, **kwargs):
        self.multiplier = kwargs.pop('multiplier', 1000)
        super().__init__(*args, **kwargs)

    @property
    def unit(self):
        return timedelta(seconds=1) / int(self.multiplier)

    def to_representation(self, obj):
        if not isinstance(obj, datetime):
            return None

        # A naive datetime is in the default time zone.
        if is_naive(obj):
            obj = make_aware(obj, get_default_timezone())

        return (obj - self.EPOCH) // self.unit

    def to_internal_value(self, obj):
        # int() takes a bool, which would read as a date in 1970.
        if isinstance(obj, bool):
            self.fail('invalid')

        try:
            return localtime(self.EPOCH + self.unit * int(obj))
        except (TypeError, ValueError, OverflowError):
            self.fail('invalid')


class EnumField(serializers.ChoiceField):
    """
    Enum field for multiple choice enum values.
    """

    def __init__(self, enum, choices=None, **kwargs):
        self.enum = enum
        kwargs['choices'] = choices if choices else enum.choices()
        super().__init__(**kwargs)

    def to_representation(self, obj):
        try:
            return obj.value
        except AttributeError:
            return obj

    def to_internal_value(self, data):
        try:
            # Check if the data is present inside self.choices
            if not (any(
                    self.enum(key) == self.enum(data) for key
                    in self.choices.keys())):
                raise ValueError
            return self.enum(data)
        except ValueError:
            self.fail('invalid_choice', input=data)
