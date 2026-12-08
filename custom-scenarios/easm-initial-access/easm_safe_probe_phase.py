"""AttackIQ phase adapter for the shared EASM safe-probe engine."""

from collections.abc import Mapping

from easm_safe_probe import ProbeConfigurationError, execute_probe, validate_configuration
from fsf_core.ai_logging.decorators import log_execution
from fsf_core.exceptions.invalid_parameter_error import InvalidParameterError
from fsf_core.phase.abstract_phase import AbstractPhase
from fsf_core.phase.mixins.parameter_validation import ParameterValidationMixin, PhaseSchema
from marshmallow import fields, validate


class EasmSafeProbePhaseParamsSchema(PhaseSchema):
    target_url = fields.String(required=True, validate=validate.Length(min=1, max=2048))
    observed_product = fields.String(required=True, validate=validate.Length(max=120))
    observed_version = fields.String(required=True, validate=validate.Length(max=80))
    approved = fields.Boolean(required=True)
    prerequisites_confirmed = fields.Boolean(required=True)
    source_zone = fields.String(required=True, validate=validate.Length(max=120))
    source_zone_approved = fields.Boolean(required=True)
    timeout_seconds = fields.Integer(
        required=True,
        strict=True,
        validate=validate.Range(min=1, max=30),
    )
    verify_tls = fields.Boolean(required=True)


class EasmSafeProbePhase(ParameterValidationMixin, AbstractPhase):
    """Base phase that validates all gates and reports response metadata only."""

    params_schema = EasmSafeProbePhaseParamsSchema
    Profile: Mapping[str, object] = {}

    @log_execution
    def __init__(
        self,
        is_phase_critical,
        target_url,
        observed_product,
        observed_version,
        approved,
        prerequisites_confirmed,
        source_zone,
        source_zone_approved,
        timeout_seconds,
        verify_tls,
    ):
        super().__init__(is_phase_critical)
        self.get_validated_params(locals())
        self.target_url = target_url
        self.observed_product = observed_product
        self.observed_version = observed_version
        self.approved = approved
        self.prerequisites_confirmed = prerequisites_confirmed
        self.source_zone = source_zone
        self.source_zone_approved = source_zone_approved
        self.timeout_seconds = timeout_seconds
        self.verify_tls = verify_tls

    @log_execution
    def setup(self):
        try:
            validate_configuration(
                self.target_url,
                self.observed_product,
                self.observed_version,
                self.approved,
                self.prerequisites_confirmed,
                self.source_zone,
                self.source_zone_approved,
                self.timeout_seconds,
                self.verify_tls,
                self.Profile,
            )
        except ProbeConfigurationError as exc:
            raise InvalidParameterError(str(exc)) from exc
        return True

    @log_execution
    def run(self):
        try:
            result = execute_probe(
                self.target_url,
                self.observed_product,
                self.observed_version,
                self.approved,
                self.prerequisites_confirmed,
                self.source_zone,
                self.source_zone_approved,
                self.timeout_seconds,
                self.verify_tls,
                self.Profile,
            )
        except ProbeConfigurationError as exc:
            raise InvalidParameterError(str(exc)) from exc

        if not result.observations:
            self.phase_reporter.info(
                f"decision={result.decision}_{result.gate_reason} status_class=none timing_ms=0 "
                f"bounded_content_length=none outcome={result.outcome}"
            )
        for observation in result.observations:
            reporter = (
                self.phase_reporter.finding
                if observation.outcome == "possible_exposure"
                else self.phase_reporter.info
            )
            content_length = (
                observation.bounded_content_length
                if observation.bounded_content_length is not None
                else "none"
            )
            reporter(
                f"decision={result.decision} status_class={observation.status_class} "
                f"timing_ms={observation.elapsed_ms} bounded_content_length={content_length} "
                f"outcome={observation.outcome}"
            )
        return result.phase_success

    @log_execution
    def cleanup(self):
        return True
