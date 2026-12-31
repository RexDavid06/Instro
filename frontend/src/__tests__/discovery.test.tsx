import {afterEach,describe,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {MemoryRouter} from 'react-router-dom';
import {api,Musician,User} from '../api';
import {AuthContext} from '../App';
import {Discover} from '../pages/Public';

const client:User={id:22,username:'client',email:'client@example.com',display_name:'Client',role:'client'};
const nearbyMusician:Musician={id:8,display_name:'Ama Keys',instruments:[{id:1,name:'Piano',slug:'piano'}],primary_instrument:{id:1,name:'Piano',slug:'piano'},years_experience:5,bio:'A local pianist ready for your next event.',city:'Accra',country:'Ghana',avatar_url:'',created_at:'2026-01-01T00:00:00Z',profile_complete:true,demo_video_url:null,distance_km:2.4};

function renderDiscover(){
  const queryClient=new QueryClient({defaultOptions:{queries:{retry:false}}});
  return render(<QueryClientProvider client={queryClient}><MemoryRouter><AuthContext.Provider value={{user:client,setUser:vi.fn(),logout:vi.fn()}}><Discover/></AuthContext.Provider></MemoryRouter></QueryClientProvider>);
}

afterEach(()=>{cleanup();sessionStorage.clear();vi.restoreAllMocks()});

describe('musician discovery location',()=>{
  it('falls back to manual city search when browser location is denied',async()=>{
    const get=vi.spyOn(api,'get').mockResolvedValue({data:{results:[],count:0,next:null}} as never);
    Object.defineProperty(navigator,'geolocation',{configurable:true,value:{getCurrentPosition:(_success:unknown,failure:(error:unknown)=>void)=>failure({code:1})}});
    renderDiscover();
    fireEvent.click(await screen.findByRole('button',{name:/Use my location/}));
    expect(await screen.findByText(/Location access was declined or unavailable/)).toBeInTheDocument();
    fireEvent.change(screen.getByRole('textbox',{name:'Search by city'}),{target:{value:'Accra'}});
    await waitFor(()=>expect(get).toHaveBeenCalledWith(expect.stringContaining('city=Accra')));
    expect(get.mock.calls.every(([url])=>!String(url).includes('latitude='))).toBe(true);
  });

  it('uses the nearby endpoint after an explicit geolocation choice and shows approximate distance',async()=>{
    vi.spyOn(api,'get').mockResolvedValue({data:{results:[],count:0,next:null}} as never);
    const post=vi.spyOn(api,'post').mockResolvedValue({data:{results:[nearbyMusician],count:1,next:null}} as never);
    Object.defineProperty(navigator,'geolocation',{configurable:true,value:{getCurrentPosition:(success:(position:{coords:{latitude:number;longitude:number}})=>void)=>success({coords:{latitude:5.6037,longitude:-0.187}})}});
    renderDiscover();
    fireEvent.click(await screen.findByRole('button',{name:/Use my location/}));
    await waitFor(()=>expect(post).toHaveBeenCalledWith('/musicians/nearby/?page=1',expect.objectContaining({latitude:5.6037,longitude:-0.187,ordering:'distance'})));
    expect(await screen.findByText('2.4 km away')).toBeInTheDocument();
  });
});
