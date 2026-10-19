import {describe,it,expect} from 'vitest';
import {zipSync,strToU8} from 'fflate';
import {compactPayload} from './compact_payload';

describe('private runtime compaction',()=>{
 it('reconstructs both exact ZIPs and templates while sharing compressed member bytes',()=>{
  const binary=Uint8Array.from({length:10000},(_,i)=>(i*31)%251);
  const fixed=Buffer.from(zipSync({'Fixed.bundle/Contents/shared.dll':binary,'Fixed.bundle/Contents/entry.py':strToU8('fixed')}));
  const side=Buffer.from(zipSync({'Side.bundle/Contents/shared.dll':binary,'Side.bundle/Contents/entry.py':strToU8('side')}));
  const template=Buffer.from('private licensed input');
  const p=compactPayload({bundle:fixed.toString('base64'),template:template.toString('base64'),bundleSha256:'fixed',sideHung:{bundle:side.toString('base64'),template:template.toString('base64'),genericTemplate:Buffer.from('generic').toString('base64'),bundleSha256:'side',enabled:false}});
  const restore=(refs:number[])=>Buffer.concat(refs.map(i=>Buffer.from(p.chunks[i],'base64')));
  expect(restore(p.bundleRefs)).toEqual(fixed);expect(restore(p.sideHung.bundleRefs)).toEqual(side);expect(restore(p.templateRefs)).toEqual(template);expect(p.sideHung.templateRefs).toEqual(p.templateRefs);expect(p.bundleRefs[1]).toBe(p.sideHung.bundleRefs[1]);expect(p.sideHung.enabled).toBe(false);
 });
});
