import axios,{InternalAxiosRequestConfig} from 'axios';
const productionApiUrl='https://instro-backend-1sf2.onrender.com/api/v1';
export const api=axios.create({baseURL:import.meta.env.VITE_API_URL||(import.meta.env.PROD?productionApiUrl:'http://localhost:8000/api/v1'),timeout:15000});
export const MAX_DEMO_UPLOAD_BYTES=45*1024*1024;
type RetriableConfig=InternalAxiosRequestConfig&{_sessionRetried?:boolean;_sessionExpired?:boolean};
type TokenPair={access?:string;refresh?:string};
let refreshInFlight:Promise<string>|null=null;
export function clearSessionTokens(){localStorage.removeItem('instro_access');localStorage.removeItem('instro_refresh')}
function refreshAccessToken():Promise<string>{
  if(refreshInFlight)return refreshInFlight;
  const refresh=localStorage.getItem('instro_refresh');
  if(!refresh)return Promise.reject(new Error('No refresh token is available.'));
  refreshInFlight=axios.post<TokenPair>(`${api.defaults.baseURL}/auth/token/refresh/`,{refresh},{timeout:10000}).then(({data})=>{
    if(typeof data.access!=='string'||!data.access)throw new Error('The server returned an invalid token response.');
    localStorage.setItem('instro_access',data.access);
    if(data.refresh)localStorage.setItem('instro_refresh',data.refresh);
    return data.access;
  }).catch((error:unknown)=>{
    if(axios.isAxiosError(error)&&(error.response?.status===400||error.response?.status===401))clearSessionTokens();
    throw error;
  }).finally(()=>{refreshInFlight=null});
  return refreshInFlight;
}
export async function restoreAccessToken():Promise<string>{return refreshAccessToken()}
export function isSessionExpired(error:unknown):boolean{
  if(!axios.isAxiosError(error))return false;
  const config=error.config as RetriableConfig|undefined;
  return !!config?._sessionExpired;
}
api.interceptors.request.use(config=>{const token=localStorage.getItem('instro_access');if(token)config.headers.Authorization=`Bearer ${token}`;return config;});
api.interceptors.response.use(r=>r,async(error:unknown)=>{
  if(!axios.isAxiosError(error))return Promise.reject(error);
  const original=error.config as RetriableConfig|undefined;
  if(error.response?.status!==401||!original||String(original.url||'').includes('/auth/token/'))return Promise.reject(error);
  if(original._sessionRetried){original._sessionExpired=true;clearSessionTokens();return Promise.reject(error)}
  original._sessionRetried=true;
  if(!localStorage.getItem('instro_refresh')){original._sessionExpired=true;clearSessionTokens();return Promise.reject(error)}
  try{
    const access=await refreshAccessToken();
    original.headers.Authorization=`Bearer ${access}`;
    return api(original);
  }catch(refreshError){
    if(axios.isAxiosError(refreshError)&&(refreshError.response?.status===400||refreshError.response?.status===401)){
      original._sessionExpired=true;
      return Promise.reject(error);
    }
    return Promise.reject(refreshError);
  }
});

export type User={id:number;username:string;email:string;display_name:string;role:'musician'|'client';google_linked?:boolean};
export type Instrument={id:number;name:string;slug:string};
export type Musician={id:number;display_name:string;instruments:Instrument[];primary_instrument:Instrument;years_experience:number;bio:string;city:string;country:string;avatar_url:string;created_at:string;profile_complete:boolean;demo_video_url:string|null;distance_km:number|null};
export type Booking={id:number;musician_id?:number;musician_name:string;client_name:string;event_name:string;event_type:string;event_date:string;start_time:string;end_time:string;location:string;notes:string;offered_fee:string|null;currency:string;status:string;created_at:string};
export const DEFAULT_CURRENCY='NGN';
export const CURRENCY_OPTIONS=[{code:'NGN',symbol:'₦',label:'Nigerian Naira (₦)'},{code:'GHS',symbol:'₵',label:'Ghanaian Cedi (₵)'},{code:'KES',symbol:'KSh',label:'Kenyan Shilling (KSh)'},{code:'ZAR',symbol:'R',label:'South African Rand (R)'},{code:'USD',symbol:'$',label:'US Dollar ($)'},{code:'GBP',symbol:'£',label:'British Pound (£)'},{code:'EUR',symbol:'€',label:'Euro (€)'}] as const;
export function formatOfferedFee(amount:string|number|null|undefined,currency:string=DEFAULT_CURRENCY):string{
  if(amount===null||amount===undefined||amount==='')return 'Not specified';
  const value=typeof amount==='number'?amount:Number(amount);
  if(!Number.isFinite(value)||value<=0)return 'Not specified';
  const code=(currency||DEFAULT_CURRENCY).toUpperCase();
  const symbol=CURRENCY_OPTIONS.find(o=>o.code===code)?.symbol;
  const fractionDigits=Number.isInteger(value)?0:2;
  const locale=code==='NGN'?'en-NG':'en-US';
  try{const formatted=new Intl.NumberFormat(locale,{style:'currency',currency:code,minimumFractionDigits:fractionDigits,maximumFractionDigits:2}).format(value);const prefix=symbol?(/^[A-Za-z]/.test(symbol)?`${symbol} `:symbol):'';return prefix?formatted.replace(new RegExp(`^${code}\\s*`),prefix):formatted}
  catch{return `${symbol||code} ${value.toLocaleString(locale,{minimumFractionDigits:fractionDigits,maximumFractionDigits:2})}`}
}
export function isValidOfferedFee(amount:unknown):boolean{
  if(typeof amount==='boolean'||amount===null||amount===undefined||amount==='')return false;
  const value=typeof amount==='number'?amount:Number(String(amount).trim());
  if(!Number.isFinite(value)||value<0.01||value>9999999999.99)return false;
  return /^\d+(?:\.\d{1,2})?$/.test(String(amount).trim());
}
export type FeedbackCategory='bug_report'|'feature_suggestion'|'general_feedback'|'user_safety_report';
export type FeedbackSubmission={id:number;user:number;role_snapshot:'client'|'musician';category:FeedbackCategory;subject:string;description:string;page_url:string;device_info:string;status:string;admin_notes?:string;created_at:string;updated_at:string};
export const submitFeedback=(data:{category:FeedbackCategory;subject:string;description:string;page_url:string;device_info:string})=>api.post<FeedbackSubmission>('/feedback/',data);
export const errorMessage=(e:unknown)=>{if(axios.isAxiosError(e)){const d=e.response?.data;if(typeof d==='string')return /<\/?(?:html|body|!doctype)\b/i.test(d)?'The server could not complete your request. Please try again.':d;if(d&&typeof d==='object')return Object.values(d).flat().join(' ');if(!e.response){if(e.code==='ECONNABORTED'||e.code==='ETIMEDOUT')return 'Instro took too long to respond. Check your connection and try again.';return 'Instro could not be reached. Check your connection and try again.'}if(e.response.status===429)return 'Too many requests. Wait a moment and try again.';if(e.response.status>=500)return 'Instro is temporarily unavailable. Please try again shortly.';if(e.response.status===403)return 'Your account is not allowed to access this session.';return 'The server could not verify your session. Please try again.'}return 'Something went wrong. Please try again.'};
