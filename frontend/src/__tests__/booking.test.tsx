import {afterEach,expect,it,vi} from 'vitest';
import type {ReactElement} from 'react';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Route,Routes} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {api,Booking,Musician,User,formatOfferedFee} from '../api';
import {AuthContext} from '../App';
import {Profile} from '../pages/Public';
import {BookingDetail,Bookings,Dashboard} from '../pages/Private';
const musician:Musician={id:9,display_name:'Amara Keys',instruments:[{id:1,name:'Piano',slug:'piano'}],primary_instrument:{id:1,name:'Piano',slug:'piano'},years_experience:8,bio:'Experienced pianist for live events, church services, and studio recording sessions.',city:'Accra',country:'Ghana',avatar_url:'',created_at:'2026-01-01T00:00:00Z',profile_complete:true,demo_video_url:null,distance_km:null};
const client:User={id:2,username:'event-client',email:'client@example.com',display_name:'Event Client',role:'client'};
const musicianUser:User={id:9,username:'musician',email:'musician@example.com',display_name:'Amara Keys',role:'musician'};
const booking:Booking={id:31,musician_name:'Amara Keys',client_name:'Event Client',event_name:'Wedding Reception',event_type:'wedding',event_date:'2027-01-20',start_time:'18:00',end_time:'21:00',location:'Port Harcourt',notes:'',offered_fee:'150000.00',currency:'NGN',status:'pending',created_at:'2026-12-01T00:00:00Z'};
const renderWithProviders=(element:ReactElement,user:User,route='/')=>{
  const queryClient=new QueryClient({defaultOptions:{queries:{retry:false}}});
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[route]}><AuthContext.Provider value={{user,setUser:vi.fn(),logout:vi.fn()}}>{element}</AuthContext.Provider></MemoryRouter></QueryClientProvider>);
};
const fillBookingForm=()=>{
  fireEvent.change(screen.getByLabelText('Event name'),{target:{value:'Evening reception'}});
  fireEvent.change(screen.getByLabelText('Event type'),{target:{value:'wedding'}});
  fireEvent.change(screen.getByLabelText('Event date'),{target:{value:'2027-01-15'}});
  fireEvent.change(screen.getByLabelText('Start time'),{target:{value:'18:00'}});
  fireEvent.change(screen.getByLabelText('End time'),{target:{value:'21:00'}});
  fireEvent.change(screen.getByLabelText('Event location'),{target:{value:'Accra, Ghana'}});
};
afterEach(()=>{cleanup();vi.restoreAllMocks()});
it('submits a booking request from a musician profile',async()=>{
  vi.spyOn(api,'get').mockResolvedValue({data:musician} as never);
  const post=vi.spyOn(api,'post').mockResolvedValue({data:{id:31,status:'pending'}} as never);
  renderWithProviders(<Routes><Route path="/musicians/:id" element={<Profile/>}/></Routes>,client,'/musicians/9');
  fireEvent.click(await screen.findByRole('button',{name:/Request a booking/}));
  expect(screen.getByText("Enter the amount you're offering to pay the musician for this event.")).toBeInTheDocument();
  expect(screen.getByLabelText('Currency')).toHaveValue('NGN');
  fillBookingForm();
  fireEvent.change(screen.getByLabelText('Offered Fee'),{target:{value:'150000'}});
  fireEvent.click(screen.getByRole('button',{name:/Send booking request/}));
  await waitFor(()=>expect(post).toHaveBeenCalledWith('/bookings/',expect.objectContaining({musician_id:9,event_name:'Evening reception',event_type:'wedding',offered_fee:'150000',currency:'NGN'})));
  expect(await screen.findByText('Your request is on its way.')).toBeInTheDocument();
});
it('rejects invalid offered fees before submitting and supports other currencies',async()=>{
  vi.spyOn(api,'get').mockResolvedValue({data:musician} as never);
  const post=vi.spyOn(api,'post').mockResolvedValue({data:{id:31,status:'pending'}} as never);
  renderWithProviders(<Routes><Route path="/musicians/:id" element={<Profile/>}/></Routes>,client,'/musicians/9');
  fireEvent.click(await screen.findByRole('button',{name:/Request a booking/}));
  fillBookingForm();
  const form=screen.getByRole('button',{name:/Send booking request/}).closest('form')!;
  for(const value of ['0','-100','abc','150000.123']){
    fireEvent.change(screen.getByLabelText('Offered Fee'),{target:{value}});
    fireEvent.submit(form);
    expect(await screen.findByText(/Enter a valid offered fee greater than zero/)).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  }
  fireEvent.change(screen.getByLabelText('Offered Fee'),{target:{value:'2500.50'}});
  fireEvent.change(screen.getByLabelText('Currency'),{target:{value:'GHS'}});
  fireEvent.click(screen.getByRole('button',{name:/Send booking request/}));
  await waitFor(()=>expect(post).toHaveBeenCalledWith('/bookings/',expect.objectContaining({offered_fee:'2500.50',currency:'GHS'})));
});

it('does not show a booking form to musician accounts',async()=>{
  vi.spyOn(api,'get').mockResolvedValue({data:musician} as never);
  renderWithProviders(<Routes><Route path="/musicians/:id" element={<Profile/>}/></Routes>,musicianUser,'/musicians/9');
  expect(await screen.findByText(/Musician accounts can’t send booking requests/)).toBeInTheDocument();
  expect(screen.queryByRole('button',{name:/Request a booking/})).not.toBeInTheDocument();
});

it('shows the offered fee on incoming booking requests and details for musicians',async()=>{
  vi.spyOn(api,'get').mockImplementation((url:string)=>{
    if(url==='/bookings/')return Promise.resolve({data:{results:[booking]}} as never);
    if(url==='/dashboard/')return Promise.resolve({data:{counts:{pending:1},total:1,recent:[booking]}} as never);
    if(url==='/musicians/me/profile/')return Promise.resolve({data:musician} as never);
    return Promise.resolve({data:booking} as never);
  });
  renderWithProviders(<Bookings/>,musicianUser,'/bookings');
  expect(await screen.findByText('NEW BOOKING REQUEST')).toBeInTheDocument();
  expect(screen.getByText('PROPOSED GIG FEE')).toBeInTheDocument();
  expect(screen.getByText('₦150,000')).toBeInTheDocument();
  expect(screen.getByText('Wedding Reception')).toBeInTheDocument();
  expect(screen.getByText(/Port Harcourt/)).toBeInTheDocument();
  expect(screen.getByText(/January 20, 2027/)).toBeInTheDocument();
  cleanup();
  renderWithProviders(<BookingDetail/>,musicianUser,'/bookings/31');
  expect(await screen.findByText('PROPOSED GIG FEE')).toBeInTheDocument();
  const fee=screen.getByText('₦150,000');
  expect(fee.compareDocumentPosition(screen.getByText('CURRENT STATUS'))&Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getByText('Port Harcourt')).toBeInTheDocument();
  expect(screen.getByRole('button',{name:/Accept request/})).toBeInTheDocument();
  expect(screen.getByRole('button',{name:/Decline/})).toBeInTheDocument();
  cleanup();
  renderWithProviders(<Dashboard/>,musicianUser,'/dashboard');
  expect(await screen.findAllByText('₦150,000')).toHaveLength(1);
});

it('shows the offered fee on sent booking details and dashboard for clients',async()=>{
  vi.spyOn(api,'get').mockImplementation((url:string)=>{
    if(url==='/dashboard/')return Promise.resolve({data:{counts:{pending:1},total:1,recent:[booking]}} as never);
    if(url==='/musicians/me/profile/')return Promise.resolve({data:null} as never);
    return Promise.resolve({data:booking} as never);
  });
  renderWithProviders(<BookingDetail/>,client,'/bookings/31');
  expect(await screen.findByText('OFFERED FEE')).toBeInTheDocument();
  expect(screen.getByText('₦150,000')).toBeInTheDocument();
  cleanup();
  renderWithProviders(<Dashboard/>,client,'/dashboard');
  expect(await screen.findAllByText('₦150,000')).toHaveLength(1);
});

it('keeps the original offered fee visible across statuses and currencies',async()=>{
  const history:Booking[]=[
    {...booking,id:32,status:'accepted',offered_fee:'2500.50',currency:'GHS'},
    {...booking,id:33,status:'declined',offered_fee:'1200',currency:'USD'},
    {...booking,id:34,status:'completed',offered_fee:'980.25',currency:'EUR'},
    {...booking,id:35,status:'pending',offered_fee:'45000',currency:'KES'}
  ];
  vi.spyOn(api,'get').mockResolvedValue({data:{results:history}} as never);
  renderWithProviders(<Bookings/>,musicianUser,'/bookings');
  expect(await screen.findAllByText('OFFERED FEE')).toHaveLength(3);
  expect(screen.getByText('NEW BOOKING REQUEST')).toBeInTheDocument();
  expect(screen.getByText('PROPOSED GIG FEE')).toBeInTheDocument();
  for(const amount of ['₵2,500.50','$1,200','€980.25','KSh 45,000'])expect(screen.getByText(amount)).toBeInTheDocument();
  cleanup();
  renderWithProviders(<Bookings/>,client,'/bookings');
  expect(await screen.findAllByText('OFFERED FEE')).toHaveLength(4);
});

it('keeps accept and decline actions working from the incoming request card',async()=>{
  const post=vi.spyOn(api,'post').mockResolvedValue({data:{}} as never);
  vi.spyOn(api,'get').mockResolvedValue({data:{results:[booking]}} as never);
  renderWithProviders(<Bookings/>,musicianUser,'/bookings');
  fireEvent.click(await screen.findByRole('button',{name:/Accept request/}));
  await waitFor(()=>expect(post).toHaveBeenCalledWith('/bookings/31/respond/',{decision:'accepted'}));
  fireEvent.click(screen.getByRole('button',{name:/Decline/}));
  await waitFor(()=>expect(post).toHaveBeenCalledWith('/bookings/31/respond/',{decision:'declined'}));
});

it('formats offered fees by currency and handles legacy bookings',()=>{
  expect(formatOfferedFee('150000.00','NGN')).toBe('₦150,000');
  expect(formatOfferedFee('150000.50','NGN')).toBe('₦150,000.50');
  expect(formatOfferedFee('2500','USD')).toBe('$2,500');
  expect(formatOfferedFee('2500.50','GHS')).toBe('₵2,500.50');
  expect(formatOfferedFee('45000','KES')).toBe('KSh 45,000');
  expect(formatOfferedFee('1200','ZAR')).toBe('R 1,200');
  expect(formatOfferedFee('900','GBP')).toBe('£900');
  expect(formatOfferedFee('980.25','EUR')).toBe('€980.25');
  expect(formatOfferedFee(null,'NGN')).toBe('Not specified');
  expect(formatOfferedFee('0','NGN')).toBe('Not specified');
});
