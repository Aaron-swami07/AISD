"""Guarded combined activation acceptance on the exclusive test target only."""
import json,logging,unittest


def suite():
    from ops.run_sports_regression_acceptance import suite as sports
    from ops.local_activation_cases import LocalActivationCases
    return unittest.TestSuite([sports(),unittest.defaultTestLoader.loadTestsFromTestCase(LocalActivationCases)])


def main():
    from ops.activation_bundle import sources,load_overlay
    from ops.run_sports_workflow_acceptance import main as run
    return run(suite_factory=suite,source_provider=sources,overlay_provider=load_overlay,
        report_name='local-activation-acceptance-result.json',expected_count=35,approval_prefix='LOCAL_ACTIVATION')


if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps({'acceptance_stopped':True,'details_redacted':True,'retry_requires_review':True}))
        raise SystemExit(1) from None
