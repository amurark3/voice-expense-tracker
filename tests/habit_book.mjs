// Fixed inputs shared with the browser story. No production calculations here.
export const finding = {id:'often:swiggy',kind:'often',name:'Swiggy',count:8,total:2790,saves:1328,
  weeks:[420,610,780,980],rising:true,weekday:null,usual:null,path_gain:3800,
  title:'Swiggy went from ₹420 to ₹980 a week',text:'Skipping every other order could leave ₹1,328 a month.'};
export const book = {
  ready:true,missing:null,expenses:64,could_free:2150,
  goal:{id:1,name:'Goa trip',fixed:true,percent:20,sooner:null},
  findings:[finding,
    {...finding,id:'day',kind:'day',name:'Saturday',count:4,total:2560,saves:560,weeks:null,rising:false,
      weekday:6,usual:{day:640,other:210},title:'Saturdays cost more',text:'₹640 against ₹210.',path_gain:1700},
    {...finding,id:'small',kind:'small',name:'Tea',saves:180,count:18,title:'Little buys',text:'Mostly tea.',path_gain:null},
    {...finding,id:'same',kind:'same',saves:90,title:'Still using it?',text:'Consider cancelling.',path_gain:null},
    {...finding,id:'well',kind:'well',saves:0,title:'Fewer rides',text:'₹300 less.',path_gain:null}],
  try:null,done:{kept:3,ended:4,put:1120},nudges:true,nudge:null,
  where:[{category:'eating_out',amount:3900,keep:1888},{category:'local_travel',amount:1900,keep:0}],
  grid_from:'2026-11-29',weekday:6,grid:[0,30,20,50,0,40,640,80,10,0,20,30,40,520,90,0,20,30,40,10,800,100,0,30,40,20,0,600],
  path:{from:'2026-12-26',to:'2027-03-31',target:50000,now:[18500,46200],with:[18500,50000],gain:3800},
};
export const empty = {...book,ready:false,missing:{days:5,expenses:8},expenses:2,could_free:0,
  findings:[],goal:null,where:[],grid:[],weekday:null,path:null,done:{kept:0,ended:0,put:0}};
export const attempt = {id:12,finding:finding.id,name:'Swiggy',from:'2026-12-20',to:'2026-12-26',
  limit:1,count:1,usual:2,saved:310,state:'running',title:'One Swiggy order this week',text:'I’ll keep count.',
  days:['clear','empty','bought','clear','ahead','ahead','ahead'].map((state,i)=>({date:'2026-12-'+(20+i),state}))};
