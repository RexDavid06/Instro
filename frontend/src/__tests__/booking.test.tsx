import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Route,Routes} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {api,Musician,User} from '../api';
import {AuthContext} from '../App';
import {Profile} from '../pages/Public';
const musician:Musician={id:9,display_name:'Amara Keys',instruments:[{id:1,name:'Piano',slug:'piano'}],primary_instrument:{id:1,name:'Piano',slug:'piano'},years_experience:8,bio:'Experienced pianist for live events, church services, and studio recording sessions.',city:'Accra',country:'Ghana',avatar_url:'',created_at:'2026-01-01T00:00:00Z',profile_complete:true,demo_video_url:null,distance_km:null};
const client:User={id:2,username:'event-client',email:'client@example.com',display_name:'Event Client',role:'client'};
afterEach(()=>{cleanup();vi.restoreAllMocks()});
it('submits a booking request from a musician profile',async()=>{
  vi.spyOn(api,'get').mockResolvedValue({data:musician} as never);
  const post=vi.spyOn(api,'post').mockResolvedValue({data:{id:31,status:'pending'}} as never);
  const queryClient=new QueryClient({defaultOptions:{queries:{retry:false}}});
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/musicians/9']}><AuthContext.Provider value={{user:client,setUser:vi.fn(),logout:vi.fn()}}><Routes><Route path="/musicians/:id" element={<Profile/>}/></Routes></AuthContext.Provider></MemoryRouter></QueryClientProvider>);
  fireEvent.click(await screen.findByRole('button',{name:/Request a booking/}));
  fireEvent.change(screen.getByLabelText('Event name'),{target:{value:'Evening reception'}});
  fireEvent.change(screen.getByLabelText('Event type'),{target:{value:'wedding'}});
  fireEvent.change(screen.getByLabelText('Event date'),{target:{value:'2027-01-15'}});
  fireEvent.change(screen.getByLabelText('Start time'),{target:{value:'18:00'}});
  fireEvent.change(screen.getByLabelText('End time'),{target:{value:'21:00'}});
  fireEvent.change(screen.getByLabelText('Event location'),{target:{value:'Accra, Ghana'}});
  fireEvent.click(screen.getByRole('button',{name:/Send booking request/}));
  await waitFor(()=>expect(post).toHaveBeenCalledWith('/bookings/',expect.objectContaining({musician_id:9,event_name:'Evening reception',event_type:'wedding'})));
  expect(await screen.findByText('Your request is on its way.')).toBeInTheDocument();
});

it('does not show a booking form to musician accounts',async()=>{
  vi.spyOn(api,'get').mockResolvedValue({data:musician} as never);
  const musicianUser:User={id:9,username:'musician',email:'musician@example.com',display_name:'Amara Keys',role:'musician'};
  const queryClient=new QueryClient({defaultOptions:{queries:{retry:false}}});
  render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/musicians/9']}><AuthContext.Provider value={{user:musicianUser,setUser:vi.fn(),logout:vi.fn()}}><Routes><Route path="/musicians/:id" element={<Profile/>}/></Routes></AuthContext.Provider></MemoryRouter></QueryClientProvider>);
  expect(await screen.findByText(/Musician accounts can’t send booking requests/)).toBeInTheDocument();
  expect(screen.queryByRole('button',{name:/Request a booking/})).not.toBeInTheDocument();
});
