import axios,{AxiosError,AxiosHeaders,InternalAxiosRequestConfig} from 'axios';
import {afterEach,describe,expect,it,vi} from 'vitest';
import {api,isSessionExpired} from '../api';

const user={id:7,username:'session-user',email:'session@example.com',display_name:'Session User',role:'client'};
function unauthorized(config:InternalAxiosRequestConfig){return new AxiosError('Unauthorized','ERR_BAD_REQUEST',config,undefined,{data:{detail:'Unauthorized'},status:401,statusText:'Unauthorized',headers:new AxiosHeaders(),config})}
function unavailable(config:InternalAxiosRequestConfig){return new AxiosError('Unavailable','ERR_BAD_RESPONSE',config,undefined,{data:{detail:'Unavailable'},status:503,statusText:'Service Unavailable',headers:new AxiosHeaders(),config})}
afterEach(()=>{localStorage.clear();vi.restoreAllMocks();api.defaults.adapter=undefined});

describe('session restoration',()=>{
  it('keeps and verifies an existing valid session',async()=>{
    localStorage.setItem('instro_access','valid-access');
    api.defaults.adapter=async config=>({data:user,status:200,statusText:'OK',headers:new AxiosHeaders(),config});
    await expect(api.get('/auth/me/')).resolves.toMatchObject({data:user});
    expect(localStorage.getItem('instro_access')).toBe('valid-access');
  });

  it('refreshes an expired access token and retries the same session request',async()=>{
    localStorage.setItem('instro_access','expired-access');localStorage.setItem('instro_refresh','valid-refresh');
    const refresh=vi.spyOn(axios,'post').mockResolvedValue({data:{access:'new-access',refresh:'rotated-refresh'}} as never);
    let checks=0;
    api.defaults.adapter=async config=>{checks++;if(config.headers.Authorization==='Bearer expired-access')throw unauthorized(config);return {data:user,status:200,statusText:'OK',headers:new AxiosHeaders(),config}};
    await expect(api.get('/auth/me/')).resolves.toMatchObject({data:user});
    expect(checks).toBe(2);expect(refresh).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem('instro_access')).toBe('new-access');expect(localStorage.getItem('instro_refresh')).toBe('rotated-refresh');
  });

  it('clears an expired refresh token and marks the session signed out',async()=>{
    localStorage.setItem('instro_access','expired-access');localStorage.setItem('instro_refresh','expired-refresh');
    vi.spyOn(axios,'post').mockRejectedValue(unauthorized({} as InternalAxiosRequestConfig));
    api.defaults.adapter=async config=>{throw unauthorized(config)};
    await expect(api.get('/auth/me/')).rejects.toSatisfy(isSessionExpired);
    expect(localStorage.getItem('instro_access')).toBeNull();expect(localStorage.getItem('instro_refresh')).toBeNull();
  });

  it('preserves tokens when refresh gets a temporary backend failure',async()=>{
    localStorage.setItem('instro_access','expired-access');localStorage.setItem('instro_refresh','valid-refresh');
    vi.spyOn(axios,'post').mockRejectedValue(unavailable({} as InternalAxiosRequestConfig));
    api.defaults.adapter=async config=>{throw unauthorized(config)};
    await expect(api.get('/auth/me/')).rejects.toMatchObject({response:{status:503}});
    expect(localStorage.getItem('instro_access')).toBe('expired-access');expect(localStorage.getItem('instro_refresh')).toBe('valid-refresh');
  });

  it('preserves tokens after a network interruption so a later retry can succeed',async()=>{
    localStorage.setItem('instro_access','valid-access');localStorage.setItem('instro_refresh','valid-refresh');
    let fail=true;
    api.defaults.adapter=async config=>{if(fail){fail=false;throw new AxiosError('Network Error','ERR_NETWORK',config)}return {data:user,status:200,statusText:'OK',headers:new AxiosHeaders(),config}};
    await expect(api.get('/auth/me/')).rejects.toMatchObject({code:'ERR_NETWORK'});
    expect(localStorage.getItem('instro_access')).toBe('valid-access');
    await expect(api.get('/auth/me/')).resolves.toMatchObject({data:user});
  });
});
