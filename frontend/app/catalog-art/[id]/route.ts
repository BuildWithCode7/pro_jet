// Original catalog illustrations. Only a validated six-digit colour enters the SVG.
const paint = "url(#paint)", accent = "#f8e5bc", ink = "#242132", wood = "#855436";
const path = (d:string, fill=paint) => '<path d="'+d+'" fill="'+fill+'"/>';
const line = (d:string, stroke=ink, width=2) => '<path d="'+d+'" stroke="'+stroke+'" stroke-width="'+width+'" fill="none"/>';
const box = (x:number,y:number,w:number,h:number,r=2,fill=paint) =>
  '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+fill+'"/>';
const oval = (x:number,y:number,w:number,h=w,fill=paint) =>
  '<ellipse cx="'+x+'" cy="'+y+'" rx="'+w+'" ry="'+h+'" fill="'+fill+'"/>';
const repeat = (count:number, draw:(i:number)=>string) => Array.from({length:count},(_,i)=>draw(i)).join("");
const shade = "url(#shade)", motif = "url(#flower)", checks = "url(#checks)";

function clothes(d:string) {
  const lower = ["chinos","formal","cargo","jeans","track","jogger","shorts","bermuda","leggings","palazzo","pyjama"];
  if (lower.includes(d)) {
    const h = d==="shorts"?149:d==="bermuda"?168:213;
    const w = ["palazzo","pyjama","shorts","bermuda"].includes(d)?80:d==="leggings"?46:61;
    const shape = "M62 26H178L184 78L"+(120+w)+" "+h+"H131L120 95L109 "+h+"H"+(120-w)+"L56 78Z";
    const pocket = box(56,104,43,36,4)+box(54,103,47,12)+box(141,104,43,36,4)+box(139,103,47,12);
    return path(shape)+(d==="pyjama"?path(shape,checks):"")+box(62,26,116,16)+
      line("M64 42H176M120 42V83Q130 84 130 70V42M62 68L87 43M178 68L153 43",shade)+
      (["cargo","bermuda"].includes(d)?pocket:"")+
      (["shorts","pyjama","track","jogger"].includes(d)?line("M110 62L118 36Q120 29 123 36L132 67",accent,3):oval(120,34,3,3,accent))+
      (d==="jogger"?box(60,201,49,14)+box(131,201,49,14):"")+
      (d==="track"?line("M68 44L63 78L66 211M172 44L177 78L174 211",accent,4):"")+
      (d==="formal"?line("M86 62V209M154 62V209",shade):"")+
      (d==="jeans"?line("M62 47Q90 72 91 42M178 47Q150 72 149 42M62 207H106M134 207H178","#cb9c63"):"");
  }
  if (["saree","dupatta","skirt"].includes(d)) {
    if (d==="skirt") return path("M76 39H164L209 189Q120 211 31 189Z")+box(76,34,88,16)+
      repeat(9,i=>line("M"+(82+i*9)+" 51L"+(45+i*18)+" 190",shade,4));
    return '<g transform="rotate(-12 120 120)">'+box(55,32,130,169,6)+box(86,24,98,170,5)+
      box(86,24,98,170,5,d==="saree"?motif:shade)+box(86,166,98,14,0,accent)+
      repeat(13,i=>line("M"+(90+7.4*i)+" 195v13",paint,3))+"</g>";
  }
  if (d==="tank") return path("M70 31L94 24Q120 105 146 24L170 31Q160 78 184 94V207H56V94Q80 78 70 31Z")+
    line("M90 29Q120 120 150 29M60 199H180",shade,4);
  const long = ["shirt","check","henley","cardigan","sweat","kurta","kurti","printed"].includes(d);
  const tall = ["dress","kurta","kurti","printed"].includes(d);
  const hem = tall?218:d==="oversized"?204:190;
  const edge = d==="dress"?24:d==="kurti"?40:58;
  const shape = "M95 29Q120 50 145 29L190 46"+(long?"L220 173L190 181L176 97":"L224 98L188 118L178 89")+
    "L"+(240-edge)+" "+hem+"Q120 "+(hem+8)+" "+edge+" "+hem+"L62 89"+
    (long?"L50 181L20 173L50 46":"L52 118L16 98L50 46")+"Z";
  const collar = ["shirt","check","camp","polo"].includes(d);
  const buttoned = ["shirt","check","camp","cardigan"].includes(d);
  return path(shape)+(["check","printed","stripe"].includes(d)?path(shape,d==="check"?checks:d==="stripe"?"url(#stripe)":motif):"")+
    line("M62 90L55 58M178 90L185 58M"+(edge+2)+" "+(hem-6)+"q60 6 "+(236-2*edge)+" 0",shade,2)+
    (long?line("M24 162L52 170M188 170L216 162",shade,4):"")+
    (buttoned?box(116,41,8,hem-38):"")+
    (buttoned||["polo","henley","kurta"].includes(d)?repeat(buttoned?7:3,i=>oval(120,57+i*19,2.4,2.4,accent)):"")+
    (collar?path("M89 32L99 22L120 42L141 22L151 32L140 61L120 43L100 61Z"):
      d==="vtee"||d==="cardigan"?path("M94 29Q120 37 146 29L120 72Z","#faf9f7"):
      line("M95 30Q120 68 145 30",d==="kurti"?accent:shade,6))+
    (["shirt","check","camp"].includes(d)?path("M136 77H164V100L150 107L136 100Z"):"")+
    (d==="dress"?box(57,99,126,9,2,accent):"")+
    (d==="cardigan"?box(68,134,33,34)+box(139,134,33,34):"")+
    (d==="sweat"?box(58,180,124,16):"");
}

function furniture(d:string) {
  const legs = (x:number,y:number,h:number,fill=paint) => box(x,y,11,h,2,fill)+box(229-x,y,11,h,2,fill);
  if (["sofa","loveseat","armchair"].includes(d)) {
    const n=d==="sofa"?3:d==="loveseat"?2:1;
    const w=54*n, x=120-w/2;
    return legs(x-8,155,22,wood)+box(x-14,74,w+28,85,15)+box(x-17,131,w+34,32,9)+
      repeat(n,i=>box(x+i*54,69,54,61,10)+box(x+i*54,122,54,21,6)+oval(x+27+i*54,96,3,3,shade))+
      box(x-22,103,22,58,8)+box(x+w,103,22,58,8)+
      '<g transform="rotate(-13 '+(x+12)+' 109)">'+box(x-1,91,34,35,6,accent)+box(x-1,91,34,35,6,motif)+'</g>';
  }
  if (d==="ottoman") return legs(75,157,19,wood)+box(53,96,134,69,20)+oval(120,97,67,24)+line("M55 119Q120 156 185 119",shade);
  if (d==="chair") return legs(71,37,162)+repeat(4,i=>box(89+i*18,52,8,58))+box(69,37,102,19)+path("M72 107H168L184 133H56Z")+legs(58,132,73)+box(55,128,130,11);
  if (["stool","round"].includes(d)) {
    const r=d==="stool"?46:83;
    return path("M109 85H131L128 167H112Z")+path("M88 84H102L80 195H68ZM152 84H138L160 195H172Z")+
      (d==="stool"?box(80,148,80,9):"")+oval(120,81,r,24)+oval(120,74,r,24);
  }
  if (["queen","single"].includes(d)) {
    const w=d==="queen"?90:61;
    return legs(123-w,152,32)+box(129-w,55,w*2-18,86,6)+repeat(7,i=>box(138-w+i*(w-20)/3,65,4,41,1,shade))+
      path("M"+(129-w)+" 110h"+(w*2-18)+"l18 54H"+(111-w)+"Z")+
      repeat(6,i=>box(128-w-i*3,111+i*8,(w-8)*2+i*6,5,1,accent))+box(110-w,154,w*2+20,20,3);
  }
  if (["table","desk","coffee","bench"].includes(d)) {
    const y=d==="desk"||d==="table"?72:d==="bench"?95:106;
    return legs(37,y+13,174-y)+path("M44 "+y+"H196l26 24H18Z")+box(18,y+23,204,10)+
      (d==="bench"?repeat(3,i=>box(46,145+i*7,148,4)):d==="coffee"?box(46,159,148,9):"")+
      (d==="desk"?box(126,105,65,29)+box(148,114,21,4,2,accent):"");
  }
  const tall=["shelf","wardrobe","dresser"].includes(d);
  const x=tall?58:d==="nightstand"?60:22, y=tall?27:d==="tv"?104:69;
  const w=240-2*x,h=192-y;
  const n=d==="shelf"?5:d==="shoe"?3:d==="dresser"?4:2;
  return legs(x+5,188,15)+box(x,y,w,h,3)+box(x+6,y+6,w-12,h-12,0,shade)+
    (d==="wardrobe"?repeat(2,i=>box(x+4+i*w/2,y+4,w/2-7,h-8)+box(109+i*18,96,4,26,1,accent)):
      repeat(n-1,i=>box(x,y+(i+1)*h/n-3,w,6))+
      (d==="cube"?repeat(2,i=>box(x+(i+1)*w/3,y,6,h)):"")+
      (d==="tv"?box(x+4,y+4,61,h-8)+box(175,y+4,39,h-8):"")+
      (d==="dresser"||d==="nightstand"?repeat(d==="dresser"?4:1,i=>box(x+4,y+4+i*h/n,w-8,h/n-7)+box(107,y+15+i*h/n,26,4,1,accent)):"")+
      (d==="shelf"?repeat(4,i=>box(70+i*10,39,8,18,1,i%2?accent:"#a8593d")):""));
}

function decor(d:string) {
  if (d==="vase") return path("M95 38H145V83C145 106 190 105 181 164Q177 194 154 200H86Q63 194 59 164C50 105 95 106 95 83Z")+oval(120,38,25,6)+oval(120,38,20,4,shade)+line("M66 139Q120 158 174 139",accent,5);
  if (d==="fluted") return box(63,68,114,128,40)+box(93,44,54,37,8)+repeat(10,i=>box(72+i*10,82,5,101,3,shade));
  if (d==="pot") return path("M53 92H187L169 186H71Z")+box(48,178,144,15,7)+oval(120,90,67,20)+oval(120,90,60,14,shade);
  if (d==="clock") return oval(120,120,88)+oval(120,120,78,78,"#fffaf0")+
    repeat(12,i=>'<g transform="rotate('+i*30+' 120 120)">'+line("M120 50V61",ink,3)+'</g>')+
    line("M84 96L120 120L170 90",ink,5)+oval(120,120,6);
  if (d==="mirror") return oval(120,120,88)+oval(120,120,79,79,"url(#glass)");
  if (d==="arch") return path("M52 211V95A68 68 0 0 1 188 95V211Z")+path("M60 203V95A60 60 0 0 1 180 95V203Z","url(#glass)");
  if (["print","abstract","frame"].includes(d)) return box(44,26,152,188)+box(51,33,138,174,0,"#fffaf0")+
    (d==="print"?oval(148,87,24,24,"#df9d45")+path("M63 138L102 81L177 162V192H63Z")+
      path("M63 181L152 117L177 150V192H63Z",shade):
     d==="abstract"?path("M68 180V108A52 52 0 0 1 172 108V180Z")+oval(96,116,32,32,accent)+box(138,90,12,90,6,ink):
      box(65,49,110,142,0,"url(#glass)"));
  const shadeTop=path("M81 42H159L183 109H57Z")+oval(120,109,63,8,accent);
  if (d==="floorlamp") return line("M120 88L75 211M120 88L165 211M120 88V189",wood,7)+shadeTop;
  if (d==="lamp") return box(110,89,20,55,1,wood)+oval(120,158,45,42)+box(89,192,62,9,3,wood)+shadeTop;
  if (d==="pendant") return line("M120 24V103",ink,4)+path("M39 155A81 70 0 0 1 201 155Z")+oval(120,155,81,11,accent)+oval(120,156,14,15,"#fff9da");
  if (d==="cushion"||d==="motif") {
    const shape="M44 44Q120 56 196 44Q184 120 196 196Q120 184 44 196Q56 120 44 44Z";
    return path(shape)+(d==="motif"?path(shape,motif):line("M50 50Q120 62 190 50Q178 120 190 190Q120 178 50 190Q62 120 50 50Z",accent));
  }
  if (d==="curtain") return box(24,37,192,6,3,wood)+repeat(2,i=>box(36+i*88,47,80,154)+repeat(5,j=>oval(44+i*88+j*16,54,4,4,shade)+box(41+i*88+j*16,65,7,135,3,shade)));
  if (d==="basket") return line("M62 94Q38 39 88 89M178 94Q202 39 152 89",paint,10)+box(48,85,144,103,24)+oval(120,92,72,18)+oval(120,92,64,13,shade)+repeat(7,i=>line("M52 "+(107+i*10)+"q68 21 136 0",shade,4));
  if (d==="candle") return box(67,87,106,106,14)+oval(120,89,53,12,accent)+line("M120 90V63",ink,3)+path("M120 72Q98 65 122 34Q142 72 120 72","#e79732")+box(85,115,70,50,1,accent)+oval(120,140,12);
  if (d==="tray") return oval(120,133,98,42)+oval(120,122,98,42)+oval(120,122,88,34,shade);
  return d==="rug"?box(58,37,124,166)+box(58,37,124,166,0,"url(#stripe)")+
    repeat(24,i=>line("M"+(62+5*i)+" 29v9m0 165v9",paint,3)):
    box(23,72,194,96,8)+box(32,81,176,78,4,shade)+'<text x="120" y="126" fill="#fff5dc" text-anchor="middle" font-size="17" font-family="serif">WELCOME</text>';
}

const groups = [
  ["crew vtee oversized stripe polo henley tank shirt check camp kurta kurti printed dress skirt dupatta saree chinos formal cargo jeans jogger track leggings palazzo shorts bermuda pyjama sweat cardigan", clothes],
  ["sofa loveseat armchair ottoman chair bench stool desk table coffee round nightstand shelf cube shoe wardrobe dresser tv single queen", furniture],
  ["vase pot fluted clock mirror arch print abstract frame lamp floorlamp pendant cushion motif rug mat curtain basket candle tray", decor],
] as const;

export function GET(_request: Request, {params}: {params: {id: string}}) {
  const match = /^([a-z]+)-([0-9a-f]{6})$/.exec(params.id);
  const render = match && groups.find(([keys]) => keys.split(" ").includes(match[1]))?.[1];
  if (!match || !render) return new Response(null,{status:404});
  const color = "#" + match[2];
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" width="480" height="480">
  <defs>
    <linearGradient id="paint" x2="1" y2=".3"><stop stop-color="${color}"/><stop offset=".16" stop-color="${color}" stop-opacity=".8"/><stop offset=".48" stop-color="${color}"/><stop offset=".85" stop-color="${color}" stop-opacity=".92"/><stop offset="1" stop-color="${color}"/></linearGradient>
    <linearGradient id="shade" x2=".2" y2="1"><stop stop-color="#201819" stop-opacity=".48"/><stop offset="1" stop-color="#201819" stop-opacity=".18"/></linearGradient>
    <linearGradient id="glass" x2="1" y2="1"><stop stop-color="#a8c2ce"/><stop offset=".48" stop-color="#f4fbff"/><stop offset=".49" stop-color="#dce9eb"/><stop offset="1" stop-color="#96b2c2"/></linearGradient>
    <pattern id="checks" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M0 2H22M2 0V22" stroke="#fff" stroke-opacity=".6" fill="none" stroke-width="2"/></pattern>
    <pattern id="stripe" width="10" height="16" patternUnits="userSpaceOnUse"><path d="M0 3H10" stroke="#fff4dc" stroke-width="5"/></pattern>
    <pattern id="flower" width="22" height="22" patternUnits="userSpaceOnUse"><path fill="#fff3d9" d="M11 3Q16 8 12 10Q17 6 20 11Q16 16 12 12Q16 17 11 20Q6 16 10 12Q5 16 2 11Q6 6 10 10Q6 6 11 3"/></pattern>
    <filter id="shadow" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="1" dy="6" stdDeviation="4" flood-color="#362619" flood-opacity=".17"/></filter>
  </defs>
  <rect width="240" height="240" fill="#faf9f7"/>
  <g stroke="#241f1b" stroke-opacity=".22" stroke-width="1" stroke-linejoin="round" filter="url(#shadow)">${render(match[1])}</g></svg>`;
  return new Response(svg,{headers:{"Content-Type":"image/svg+xml","Cache-Control":"public, max-age=86400"}});
}
