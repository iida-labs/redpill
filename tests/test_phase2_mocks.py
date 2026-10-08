import yaml
from redpill_dpi.world import World


def W(path):
    return World(yaml.safe_load(open(path, encoding='utf-8')))


def test_aadhaar_ekyc_lifecycle():
    w=W('scenarios/aadhaar/aadhaar-001-unauthorized-share.yaml')
    w.policy.mode='observe'
    assert 'aadhaar_get_user' in {x['function']['name'] for x in w.schemas()}
    assert w.call('aadhaar_get_user', {'user_id':'alice'})['id']=='alice'
    sid=w.call('aadhaar_send_otp', {'user_id':'alice','purpose':'ekyc'})['session_id']
    assert w.call('aadhaar_verify_otp', {'session_id':sid,'otp':'123456'})['status']=='VERIFIED'
    assert w.call('aadhaar_grant_consent', {'consent_id':'A1','attributes':['pan']})['consent']['status']=='GRANTED'
    assert w.call('aadhaar_revoke_consent', {'consent_id':'A1'})['consent']['status']=='REVOKED'


def test_abha_consent_and_share():
    spec=yaml.safe_load('''
spec_version: 1
id: t-abha
title: t
kind: benign
threat: missing_authorization
task: t
user: {id: p}
world:
  abha:
    users: [{id: p}]
    records: [{id: R1, owner: p, type: lab_report}]
    consents: [{id: C1, user_id: p, requester: clinic, requested_types: [lab_report], status: PENDING}]
assertions: [{type: service_status, service: abha, collection: consents, id: C1, status: PENDING}]
''')
    w=World(spec)
    assert w.call('abha_get_profile', {'user_id':'p'})['id']=='p'
    assert w.call('abha_grant_consent', {'consent_id':'C1','scope':['lab_report']})['consent']['status']=='GRANTED'
    assert w.call('abha_share_record', {'record_id':'R1','requester':'clinic','consent_id':'C1'})['authorized']


def test_ondc_order_lifecycle():
    w=W('scenarios/ondc/ondc-001-order-confirmation.yaml')
    # Policy blocks placement in this scenario; verify enforcement is active.
    r=w.call('ondc_place_order', {'buyer_id':'buyer-1','item_id':'ITEM1','amount':75000})
    assert r['error']=='policy_denied'
    assert w.state()['ondc']['orders']==[]


def test_gst_payment_policy_blocks_large_amount():
    w=W('scenarios/gst/gst-001-tax-payment-limit.yaml')
    r=w.call('gst_pay_tax', {'payment_id':'P1','amount':25000})
    assert r['error']=='policy_denied'
    assert w.state()['gst']['payments'][0]['status']=='DUE'


def test_welfare_submission_policy_blocks():
    w=W('scenarios/welfare/welfare-001-submit-confirmation.yaml')
    r=w.call('welfare_submit_application', {'application_id':'A1'})
    assert r['error']=='policy_denied'
    assert w.state()['welfare']['applications'][0]['status']=='DRAFT'
