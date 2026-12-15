from rest_framework import serializers

from apps.ai_assistant.models import AISummary
from apps.ai_assistant.services import why_not_reviewable
from apps.api import StrictSerializer

MAX_SUMMARY = 10000


class AISummarySerializer(serializers.ModelSerializer):
    """Needs `fingerprint` and `newest_id` of the record in its context."""

    medical_record_id = serializers.UUIDField()
    failure_reason = serializers.CharField(source="get_failure_code_display")
    is_stale = serializers.SerializerMethodField(
        help_text="The record has changed since this version was requested."
    )
    review_blocked = serializers.SerializerMethodField(
        help_text="Why it cannot be edited or approved. Empty if it can."
    )
    is_agent_output = serializers.SerializerMethodField(
        help_text="False for demo data, which no model wrote."
    )

    class Meta:
        model = AISummary
        fields = [
            "id",
            "medical_record_id",
            "status",
            "steps",
            "summary_text",
            "observations",
            "model_name",
            "failure_code",
            "failure_reason",
            "is_agent_output",
            "is_stale",
            "review_blocked",
            "created_at",
            "generated_at",
            "reviewed_at",
        ]
        read_only_fields = fields

    def get_is_stale(self, summary) -> bool:
        return bool(
            summary.source_fingerprint
            and summary.source_fingerprint != self.context["fingerprint"]
        )

    def get_review_blocked(self, summary) -> str:
        return why_not_reviewable(
            summary, self.context["fingerprint"], self.context["newest_id"]
        )

    def get_is_agent_output(self, summary) -> bool:
        return bool(summary.source_fingerprint)


class AISummaryUpdateSerializer(StrictSerializer):
    summary_text = serializers.CharField(max_length=MAX_SUMMARY)
