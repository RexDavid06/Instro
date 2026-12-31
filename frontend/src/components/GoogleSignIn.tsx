import {useEffect,useRef,useState} from 'react';

type GoogleCredential={credential:string};
type GoogleIdentityServices={
  accounts:{
    id:{
      initialize:(options:{client_id:string;callback:(response:GoogleCredential)=>void;error_callback?:(error:{type:string})=>void})=>void;
      renderButton:(element:HTMLElement,options:{theme:'outline';size:'large';text:'continue_with';shape:'rectangular';width:number;logo_alignment:'left'})=>void;
    };
  };
};
declare global { interface Window { google?:GoogleIdentityServices } }

export function GoogleSignIn({clientId,disabled,onCredential}:{clientId?:string;disabled:boolean;onCredential:(credential:string)=>Promise<void>}){
  const target=useRef<HTMLDivElement>(null);
  const onCredentialRef=useRef(onCredential);
  onCredentialRef.current=onCredential;
  const [message,setMessage]=useState('');

  useEffect(()=>{
    if(!clientId){setMessage('Google sign-in is not configured for this deployment.');return}
    let active=true;
    const initialize=()=>{
      if(!active||!target.current||!window.google)return;
      window.google.accounts.id.initialize({
        client_id:clientId,
        callback:response=>{if(active&&response.credential)void onCredentialRef.current(response.credential)},
        error_callback:()=>{if(active)setMessage('Google sign-in could not open. Please try again.')},
      });
      target.current.replaceChildren();
      window.google.accounts.id.renderButton(target.current,{theme:'outline',size:'large',text:'continue_with',shape:'rectangular',width:Math.min(360,target.current.clientWidth||320),logo_alignment:'left'});
      setMessage('');
    };
    if(window.google){initialize();return()=>{active=false}}

    let script=document.querySelector<HTMLScriptElement>('script[data-google-identity]');
    if(!script){
      script=document.createElement('script');
      script.src='https://accounts.google.com/gsi/client';
      script.async=true;
      script.defer=true;
      script.dataset.googleIdentity='true';
      document.head.appendChild(script);
    }
    const handleLoad=()=>initialize();
    const handleError=()=>{if(active)setMessage('Google sign-in could not load. Check your connection and try again.')};
    script.addEventListener('load',handleLoad);
    script.addEventListener('error',handleError);
    return()=>{active=false;script?.removeEventListener('load',handleLoad);script?.removeEventListener('error',handleError)};
  },[clientId]);

  return <div className="google-auth"><div ref={target} aria-disabled={disabled} style={disabled?{opacity:0.55,pointerEvents:'none'}:undefined}/>{message&&<small role="status">{message}</small>}</div>;
}
