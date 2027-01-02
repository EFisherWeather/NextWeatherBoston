/* Everything you are likely to change lives here. */
window.CONFIG={
 name:'CBS Boston Weather Center',
 brand:'Next Weather',
 /* Highlighted counties: Census FIPS codes. All five Rhode Island counties are included. */
 highlight:['25027','25017','25025','25009','25021','25005','25001','25007','25019', // Worcester Middlesex Suffolk Essex Norfolk Bristol Barnstable Dukes Nantucket
  '25023', // Plymouth
  '33015','33011','33005','33013',                                                          // Rockingham Hillsborough Cheshire Merrimack
  '44001','44003','44005','44007','44009'],
 /* Blend weights by how far out the forecast is, in hours. Each 6-hour piece of a map uses the row for its own hours,
    and the pieces are added up. If a model is missing or stops short, the others in its row are rescaled to 100%.
    w: snow, rain and wind. t: temperature, which uses w where there is no t. ICON is read for temperature only. */
 tiers:[
  {upTo:36, name:'Under 36 hours', w:{ECMWF:30,REFS:30,AIFS:20,HRRR:10,NBM:10},t:{ECMWF:30,ICON:30,REFS:20,NBM:20}},
  {upTo:72, name:'36 to 72 hours', w:{ECMWF:30,AIFS:30,GFS:20,REFS:20},t:{ECMWF:40,ICON:40,NBM:20}},
  {upTo:168,name:'72 hours to 7 days', w:{AIFS:50,AIGFS:30,EPS:20},t:{AIFS:40,ICON:40,ECMWF:20}},            // single runs of the AIFS and AI-GFS
  {upTo:999,name:'7 to 14 days', w:{AIFSENS:60,AIGEFS:40}}],
 /* Snowfall never uses these models. Each one's share goes to the first model listed that reaches that hour, best scorer first.
    Scored on 245 snow reports from the March 2023 nor'easter, typical miss: HRRR 4.0 inches, NBM 5.4, GFS 10.2. Rain and wind are not affected. */
 notForSnow:{GFS:['HRRR','NBM']},
 /* Wind chances shown on the page, in mph. Pick any four for each. */
 wind:{gust:[30,40,50,60],sustained:[15,20,30,40]},
 /* What each name reads. amount: the run used for forecast amounts ('EPS#0' is the ensemble's control, the main ECMWF run).
    odds: the ensemble used for chances and ranges. A second entry takes over where the first one ends or is missing. */
 sources:{
  ECMWF:{label:'ECMWF',amount:['EPS#0'],odds:['EPS']},
  EPS:{label:'EPS (ECMWF ensemble)',amount:['EPS'],odds:['EPS']},
  AIFS:{label:'AIFS',amount:['AIFS','AIFSENS'],odds:['AIFSENS','AIFS']},
  GFS:{label:'GFS',amount:['GFS','GEFS'],odds:['GEFS','GFS']},
  AIGFS:{label:'AI-GFS',amount:['AIGFS','AIGEFS'],odds:['AIGEFS','AIGFS']},
  AIFSENS:{label:'AIFS ensemble',amount:['AIFSENS'],odds:['AIFSENS']},
  AIGEFS:{label:'AI-GFS ensemble',amount:['AIGEFS'],odds:['AIGEFS']},
  REFS:{label:'REFS',amount:['REFS','RRFS'],odds:['REFS']},
  HRRR:{label:'HRRR',amount:['HRRR'],odds:['HRRR']},
  NBM:{label:'NBM',amount:['NBM'],odds:['NBM']},
  ICON:{label:'ICON',amount:['ICON'],odds:['ICONEPS','ICON']}},
 /* name, latitude, longitude, shown at first, and optionally [right, down]: pixels to nudge that town's label.
    Labels are centered on their towns and slide apart only where they would overlap. */
 cities:[
  ['Boston',42.358,-71.06,1,[24,2]],['Worcester',42.263,-71.802,1],['Lexington',42.447,-71.226,1,[-46,2]],['Fitchburg',42.583,-71.802,1],
  ['Orange',42.590,-72.310,1],['Sturbridge',42.108,-72.079,1],['Norwood',42.194,-71.200,1,[-6,4]],['Plymouth',41.958,-70.667,1,[22,0]],
  ['Hyannis',41.653,-70.283,1],['Chatham',41.682,-69.960,1,[48,0]],['Provincetown',42.058,-70.179,1,[52,-8]],['Nantucket',41.284,-70.099,1,[48,4]],
  ['Vineyard Haven',41.454,-70.604,1,[46,6]],['New Bedford',41.636,-70.934,1],['Gloucester',42.616,-70.662,1,[44,1]],['Andover',42.658,-71.137,1,[-14,-12]],
  ['Lynnfield',42.539,-71.048,1,[15,3]],['Newburyport',42.812,-70.877,1,[86,-7]],['Taunton',41.900,-71.090,1],
  ['Portsmouth',43.072,-70.763,1,[68,-4]],['Nashua',42.765,-71.468,1,[-40,-4]],['Kingston',42.936,-71.053,1,[-6,-8]],['Concord',43.207,-71.538,1],['Peterborough',42.871,-71.952,1],
  ['Providence',41.824,-71.413,1],['Newport',41.490,-71.313,1],['Westerly',41.378,-71.827,1]],
 /* Two looks taken from the Next Weather logos: blue for everyday, red and black for storms */
 looks:{everyday:{logo:'logo-blue.png',field:'#022063',second:'#0348ce',title:'#022063'},storm:{logo:'logo-red.png',field:'#0d0a0c',second:'#b50b0b',title:'#0d0a0c'}},
 colors:{ink:'#141821',sea:'#b4c6d6',land:'#e1e4e8',veil:'rgba(217,221,227,.68)'}
};
