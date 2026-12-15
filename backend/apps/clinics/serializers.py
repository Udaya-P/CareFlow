from rest_framework import serializers

from apps.clinics.models import Clinic, Department


class ClinicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clinic
        fields = [
            "id",
            "name",
            "branch_code",
            "address",
            "city",
            "phone_number",
            "email",
        ]
        read_only_fields = fields


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "description"]
        read_only_fields = fields
