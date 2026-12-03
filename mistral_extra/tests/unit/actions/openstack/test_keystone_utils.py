#    Licensed under the Apache License, Version 2.0 (the "License");
#    you may not use this file except in compliance with the License.
#    You may obtain a copy of the License at
#
#        http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS,
#    WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#    See the License for the specific language governing permissions and
#    limitations under the License.

from unittest import mock

from mistral_lib.actions import context as lib_ctx
from oslotest import base

from mistral_extra.actions.openstack.utils import keystone as keystone_utils


CATALOG = {
    'methods': ['token'],
    'catalog': [{
        'type': 'compute',
        'name': 'nova',
        'endpoints': [{
            'interface': 'public',
            'region': 'RegionOne',
            'url': 'http://nova.target/v2.1',
        }],
    }]
}


class KeystoneUtilsTest(base.BaseTestCase):

    def _security_ctx(self, **kwargs):
        params = dict(
            auth_uri='http://keystone.target/v3',
            auth_token='target-token',
            project_id='target-project',
            is_target=True,
            region_name='RegionOne',
        )
        params.update(kwargs)

        return lib_ctx.SecurityContext(**params)

    @mock.patch.object(keystone_utils.context, 'ctx')
    def test_endpoint_from_given_context(self, thread_ctx):
        ctx = self._security_ctx(service_catalog=CATALOG)

        endpoint = keystone_utils.get_endpoint_for_project(
            service_type='compute', ctx=ctx
        )

        self.assertEqual('http://nova.target/v2.1', endpoint.url)
        thread_ctx.assert_not_called()

    @mock.patch.object(keystone_utils.ks_client, 'Client')
    @mock.patch.object(keystone_utils.context, 'ctx')
    def test_catalog_fetched_with_given_context(self, thread_ctx, ks_client):
        tokens = ks_client.return_value.tokens
        tokens.get_token_data.return_value = {'token': CATALOG}
        ctx = self._security_ctx()

        endpoint = keystone_utils.get_endpoint_for_project(
            service_type='compute', ctx=ctx
        )

        self.assertEqual('http://nova.target/v2.1', endpoint.url)
        ks_client.assert_called_once_with(
            token='target-token',
            tenant_id='target-project',
            auth_url='http://keystone.target/v3'
        )
        tokens.get_token_data.assert_called_once_with(
            'target-token', include_catalog=True
        )
        thread_ctx.assert_not_called()

    @mock.patch.object(keystone_utils, 'is_token_trust_scoped')
    @mock.patch.object(keystone_utils.ks_client, 'Client')
    def test_target_skips_local_trust(self, ks_client, trust_scoped):
        tokens = ks_client.return_value.tokens
        tokens.get_token_data.return_value = {'token': CATALOG}
        ctx = self._security_ctx(is_trust_scoped=True, trust_id='local-trust')

        endpoint = keystone_utils.get_endpoint_for_project(
            service_type='compute', ctx=ctx
        )

        self.assertEqual('http://nova.target/v2.1', endpoint.url)
        trust_scoped.assert_not_called()
