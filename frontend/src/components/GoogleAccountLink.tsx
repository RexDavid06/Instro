import {useState} from 'react';
import {api,errorMessage,User} from '../api';
import {GoogleSignIn} from './GoogleSignIn';

export function GoogleAccountLink({linked,onLinked}:{linked:boolean;onLinked:(user:User)=>void}){
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const clientId=import.meta.env.VITE_GOOGLE_CLIENT_ID as string|undefined;
  if(linked)return <div className="google-link-status"><span className="status status-accepted">GOOGLE CONNECTED</span><p>Your Google account is linked to this Instro account.</p></div>;
  const connect=async(credential:string)=>{
    setBusy(true);
    setError('');
    try{
      const {data}=await api.post('/auth/google/link/',{credential});
      onLinked(data as User);
    }catch(err){setError(errorMessage(err))}
    finally{setBusy(false)}
  };
  return <div className="google-link-status"><h3>Connect Google</h3><p>Link the Google account that uses the same email as this Instro account.</p><GoogleSignIn clientId={clientId} disabled={busy} onCredential={connect}/>{error&&<div className="error-banner">{error}</div>}</div>;
}
