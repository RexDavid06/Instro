import axios from 'axios';
export const api=axios.create({baseURL:import.meta.env.VITE_API_URL||'http://localhost:8000/api/v1'});
export const MAX_DEMO_UPLOAD_BYTES=45*1024*1024;
api.interceptors.request.use(config=>{const token=localStorage.getItem('instro_access'); if(token) config.headers.Authorization=`Bearer ${token}`; return config;});
api.interceptors.response.use(r=>r,async error=>{const original=error.config as (typeof error.config&{_retry?:boolean})|undefined;const refresh=localStorage.getItem('instro_refresh');if(error.response?.status===401&&original&&!original._retry&&refresh&&!String(original.url||'').includes('/auth/token/')){original._retry=true;try{const pair=(await axios.post(`${api.defaults.baseURL}/auth/token/refresh/`,{refresh})).data;localStorage.setItem('instro_access',pair.access);if(pair.refresh)localStorage.setItem('instro_refresh',pair.refresh);original.headers={...original.headers,Authorization:`Bearer ${pair.access}`};return api(original)}catch{localStorage.removeItem('instro_access');localStorage.removeItem('instro_refresh')}}return Promise.reject(error)});

export type User={id:number;username:string;email:string;display_name:string;role:'musician'|'client';google_linked?:boolean};
export type Instrument={id:number;name:string;slug:string};
export type Musician={id:number;display_name:string;instruments:Instrument[];primary_instrument:Instrument;years_experience:number;bio:string;city:string;country:string;avatar_url:string;created_at:string;profile_complete:boolean;demo_video_url:string|null;distance_km:number|null};
export type Booking={id:number;musician_id?:number;musician_name:string;client_name:string;event_name:string;event_type:string;event_date:string;start_time:string;end_time:string;location:string;notes:string;status:string;created_at:string};
export type FeedbackCategory='bug_report'|'feature_suggestion'|'general_feedback'|'user_safety_report';
export type FeedbackSubmission={id:number;user:number;role_snapshot:'client'|'musician';category:FeedbackCategory;subject:string;description:string;page_url:string;device_info:string;status:string;admin_notes:string;created_at:string;updated_at:string};
export const submitFeedback=(data:{category:FeedbackCategory;subject:string;description:string;page_url:string;device_info:string})=>api.post<FeedbackSubmission>('/feedback/',data);
export const errorMessage=(e:unknown)=>{if(axios.isAxiosError(e)){const d=e.response?.data;if(typeof d==='string')return /<\/?(?:html|body|!doctype)\b/i.test(d)?'The server could not complete your request. Please try again.':d;if(d&&typeof d==='object')return Object.values(d).flat().join(' ');return e.message;}return 'Something went wrong. Please try again.'};
