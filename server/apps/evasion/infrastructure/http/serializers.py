from rest_framework import serializers

from shared.language.api import t

from apps.evasion.domain.collections.seaside import INCLUSIONS, MAX_SWIMMING_RULES_LENGTH
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel


class OfferSerializer(serializers.ModelSerializer):
    """What the host enters in the block "Board & inclusions"."""
    inclusions = serializers.ListField(child=serializers.CharField(max_length=40), required=False,
                                       max_length=len(INCLUSIONS))
    swimming_rules = serializers.CharField(required=False, allow_blank=True, max_length=MAX_SWIMMING_RULES_LENGTH)

    class Meta:
        model = EvasionOfferModel
        fields = ['coastal_zone', 'view', 'board_type', 'inclusions', 'supervised_beach', 'swimming_rules']

    def validate_inclusions(self, codes: list[str]) -> list[str]:
        for code in codes:
            if code not in INCLUSIONS:
                raise serializers.ValidationError(t('evasion.unknown_inclusion', code=code))
        return list(dict.fromkeys(codes))  # each code once, in the host's order

    def validate_swimming_rules(self, text: str) -> str:
        return text.strip()
