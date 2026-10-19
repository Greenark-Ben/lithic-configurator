import {createHash} from 'node:crypto';

/** Deduplicate identical compressed ZIP member bytes without changing either ZIP.
 * The fixed runtime remains byte-for-byte intact; reconstruction needs no inflate.
 */
export function compactPayload(payload:any){
 const chunks:string[]=[],seen=new Map<string,number>();
 const chunk=(b:Buffer)=>{const key=createHash('sha256').update(b).digest('hex');let i=seen.get(key);if(i===undefined){i=chunks.length;chunks.push(b.toString('base64'));seen.set(key,i)}return i};
 const zip=(b:Buffer)=>{
  const refs:number[]=[];let offset=0;
  while(offset+30<=b.length&&b.readUInt32LE(offset)===0x04034b50){
   if(b.readUInt16LE(offset+6)&8)throw new Error('Private bundle uses unsupported ZIP data descriptors');
   const start=offset+30+b.readUInt16LE(offset+26)+b.readUInt16LE(offset+28),end=start+b.readUInt32LE(offset+18);
   if(end>b.length)throw new Error('Private bundle member exceeds archive');
   refs.push(chunk(b.subarray(offset,start)),chunk(b.subarray(start,end)));offset=end;
  }
  if(!refs.length)throw new Error('Private bundle is not a supported ZIP');
  refs.push(chunk(b.subarray(offset)));return refs;
 };
 const pack=(p:any):any=>({bundleRefs:zip(Buffer.from(p.bundle,'base64')),templateRefs:[chunk(Buffer.from(p.template,'base64'))],bundleSha256:p.bundleSha256,...(p.genericTemplate?{genericTemplateRefs:[chunk(Buffer.from(p.genericTemplate,'base64'))]}:{}),enabled:p.enabled,...(p.sideHung?{sideHung:pack(p.sideHung)}:{})});
 return {...pack(payload),chunks};
}
