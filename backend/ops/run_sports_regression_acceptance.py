"""Combined exact-source regression. Collection is offline; writes require approval.

Reuses the guarded workflow runner's exact test endpoint, schema checks, SMTP
block, empty baseline and full cleanup comparisons. Never changes live sources.
"""
import json
import logging
import unittest


def suite():
    from ops.sports_mysql_cases import SportsMySQLCases
    from ops.sports_workflow_cases import SportsWorkflowCases
    from ops.sports_regression_cases import SportsRegressionCases
    return unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(case)
        for case in (SportsMySQLCases,SportsWorkflowCases,SportsRegressionCases))


def main():
    from ops.run_sports_workflow_acceptance import main as guarded_main
    return guarded_main(suite_factory=suite,report_name='sports-regression-result.json',
        expected_count=27,approval_prefix='SPORTS_REGRESSION')


if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:raise SystemExit(main())
    except Exception:
        print(json.dumps({'acceptance_stopped':True,'details_redacted':True,'automatic_retry_permitted':False}))
        raise SystemExit(1) from None
