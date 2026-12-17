from datetime import date, datetime, timedelta, timezone as dt_timezone

from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework import serializers

from drf_rehive_extras.fields import TimestampField


UTC = dt_timezone.utc

INVALID = 'Incorrect date format, must be a valid millisecond timestamp.'

# 2038-01-19 03:14:08 UTC, where 2 ** 31 seconds run out.
Y2038 = 2 ** 31 * 1000


class TimestampSerializer(serializers.Serializer):
    timestamp = TimestampField()


class TimestampFieldTests(SimpleTestCase):

    def assertRoundTrips(self, field, values):
        failures = []

        for value in values:
            result = field.to_representation(field.to_internal_value(value))

            if result != value:
                failures.append((value, result))

        self.assertEqual(failures, [])

    def test_round_trip_is_exact_across_2038(self):
        self.assertRoundTrips(
            TimestampField(), range(Y2038 - 1000, Y2038 + 5000)
        )

    def test_round_trip_is_exact_far_from_the_epoch(self):
        self.assertRoundTrips(TimestampField(), [
            # 0001-01-02: midnight on the 1st is still year 0 in New York.
            -62135510400000,
            -1001,
            -1000,
            -999,
            -1,
            0,
            1,
            4102444800123,  # 2100-01-01
            32503680000001,  # 3000-01-01
            253402300799999,  # 9999-12-31 23:59:59.999
        ])

    def test_known_values(self):
        field = TimestampField()

        for value, expected in [
            (0, datetime(1970, 1, 1, tzinfo=UTC)),
            (-1, datetime(1969, 12, 31, 23, 59, 59, 999000, tzinfo=UTC)),
            (Y2038 + 2, datetime(2038, 1, 19, 3, 14, 8, 2000, tzinfo=UTC)),
            (
                253402300799999,
                datetime(9999, 12, 31, 23, 59, 59, 999000, tzinfo=UTC)
            ),
        ]:
            with self.subTest(value=value):
                self.assertEqual(field.to_internal_value(value), expected)
                self.assertEqual(field.to_representation(expected), value)

    def test_representation_rounds_down_to_the_unit(self):
        field = TimestampField()

        self.assertEqual(
            field.to_representation(
                datetime(2038, 1, 19, 3, 14, 8, 2999, tzinfo=UTC)
            ),
            Y2038 + 2
        )
        self.assertEqual(
            field.to_representation(
                datetime(1969, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)
            ),
            -1
        )

    def test_representation_ignores_the_time_zone(self):
        value = datetime(2038, 1, 19, 3, 14, 8, 2000, tzinfo=UTC)

        self.assertEqual(
            TimestampField().to_representation(
                value.astimezone(timezone.get_fixed_timezone(9 * 60))
            ),
            Y2038 + 2
        )

    def test_naive_datetime_is_in_the_default_time_zone(self):
        # tests.settings.TIME_ZONE is America/New_York: UTC-5 in January.
        naive = datetime(2038, 1, 19, 3, 14, 8, 2000)

        with timezone.override('Asia/Tokyo'):
            self.assertEqual(
                TimestampField().to_representation(naive),
                Y2038 + 2 + 5 * 3600 * 1000
            )

    def test_representation_of_a_non_datetime_is_none(self):
        field = TimestampField()

        self.assertIsNone(field.to_representation(None))
        self.assertIsNone(field.to_representation(date(2038, 1, 19)))

    def test_internal_value_is_in_the_current_time_zone(self):
        with timezone.override('Asia/Tokyo'):
            value = TimestampField().to_internal_value(0)

        self.assertEqual(value, datetime(1970, 1, 1, tzinfo=UTC))
        self.assertEqual(value.utcoffset(), timedelta(hours=9))

    def test_internal_value_accepts_a_numeric_string(self):
        self.assertEqual(
            TimestampField().to_internal_value(str(Y2038 + 2)),
            datetime(2038, 1, 19, 3, 14, 8, 2000, tzinfo=UTC)
        )

    def test_seconds(self):
        field = TimestampField(multiplier=1)

        self.assertEqual(
            field.to_internal_value(2 ** 31),
            datetime(2038, 1, 19, 3, 14, 8, tzinfo=UTC)
        )
        self.assertEqual(
            field.to_representation(
                datetime(2038, 1, 19, 3, 14, 8, 999999, tzinfo=UTC)
            ),
            2 ** 31
        )
        self.assertRoundTrips(
            field, range(2 ** 31 - 1000, 2 ** 31 + 1000)
        )

    def test_microseconds(self):
        field = TimestampField(multiplier=1000000)
        value = datetime(2038, 1, 19, 3, 14, 8, 2001, tzinfo=UTC)

        self.assertEqual(field.to_representation(value), Y2038 * 1000 + 2001)
        self.assertEqual(field.to_internal_value(Y2038 * 1000 + 2001), value)

    def test_invalid_input(self):
        field = TimestampField()

        for data in [
            '', 'abc', '1.5', None, [], {}, True, False,
            float('inf'), float('nan'), 10 ** 20, -10 ** 20,
        ]:
            with self.subTest(data=data):
                with self.assertRaises(serializers.ValidationError) as cm:
                    field.to_internal_value(data)

                self.assertEqual(cm.exception.detail, [INVALID])

    def test_internal_value_out_of_range_in_the_current_time_zone(self):
        # 9999-12-31 23:59:59.999 UTC is already year 10000 in Tokyo.
        with timezone.override('Asia/Tokyo'):
            with self.assertRaises(serializers.ValidationError) as cm:
                TimestampField().to_internal_value(253402300799999)

        self.assertEqual(cm.exception.detail, [INVALID])

    def test_serializer(self):
        serializer = TimestampSerializer(data={'timestamp': Y2038 + 2})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            TimestampSerializer(serializer.validated_data).data,
            {'timestamp': Y2038 + 2}
        )

    def test_serializer_rejects_a_bool(self):
        serializer = TimestampSerializer(data={'timestamp': True})

        self.assertFalse(serializer.is_valid())
        self.assertEqual(serializer.errors, {'timestamp': [INVALID]})
