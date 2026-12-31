import {afterEach,expect,it,vi} from 'vitest';
import {act,cleanup,render,waitFor} from '@testing-library/react';
import {GoogleSignIn} from '../components/GoogleSignIn';

afterEach(()=>{cleanup();delete window.google;vi.restoreAllMocks()});

it('passes a Google ID credential to the auth flow',async()=>{
  let credentialCallback:((response:{credential:string})=>void)|undefined;
  const initialize=vi.fn((options:{callback:(response:{credential:string})=>void})=>{credentialCallback=options.callback});
  const renderButton=vi.fn();
  window.google={accounts:{id:{initialize,renderButton}}};
  const onCredential=vi.fn().mockResolvedValue(undefined);

  render(<GoogleSignIn clientId="web-client-id" disabled={false} onCredential={onCredential}/>);
  await waitFor(()=>expect(renderButton).toHaveBeenCalled());
  expect(initialize).toHaveBeenCalledWith(expect.objectContaining({client_id:'web-client-id'}));
  act(()=>credentialCallback?.({credential:'signed-google-id-token'}));
  expect(onCredential).toHaveBeenCalledWith('signed-google-id-token');
});
