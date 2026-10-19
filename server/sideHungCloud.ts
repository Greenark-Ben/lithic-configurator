import {createBuildRequest,configurationIssues,type Configuration} from '../src/engine';
import {SIDE_HUNG_DEFINITION} from '../src/sideHung';
import {SIDE_HUNG_BUILDER,validateSideHungReport} from '../src/sideHungHandoff';

export const SIDE_HUNG_ADAPTER='lithic-window-sidehung-aps-browser/0.1.0';
export {SIDE_HUNG_BUILDER};
export function validateSideHungRequest(text:string){
 const input=JSON.parse(text),c=input.configuration as Configuration;
 if(!c||configurationIssues(c,SIDE_HUNG_DEFINITION).length||!['timber','white'].includes(c.interior)||!['graphite','white'].includes(c.exterior)||!Number.isFinite(c.openingAngleDegrees))throw new Error('Use the reviewed 880 × 1180 mm side-hung configuration and diagnostic opening angle.');
 if(typeof input.approvedAt!=='string'||!Number.isFinite(Date.parse(input.approvedAt)))throw new Error('Approve the side-hung definition before building.');
 const expected=createBuildRequest({definition:SIDE_HUNG_DEFINITION,approvedAt:input.approvedAt},c);
 if(JSON.stringify(input)!==JSON.stringify(expected))throw new Error('The side-hung request differs from its reviewed definition.');
 return c;
}
export function validateSideHungCloudReport(report:any,j:{requestSha256:string;configuration:Configuration;bundleSha256?:string}){
 if(report?.kind!=='lithic-cloud-proof-report'||report.schemaVersion!=='0.1'||report.adapter!==SIDE_HUNG_ADAPTER||report.productId!==SIDE_HUNG_DEFINITION.productId||report.sourceBuilder!==SIDE_HUNG_BUILDER||report.requestSha256!==j.requestSha256||report.bundleSha256!==j.bundleSha256||report.revitVersion!=='2024'||report.geometryMode!=='fixed-size-snapshot'||report.nativeParameterFlex!==false||report.manufacturerApproved!==false||report.visualReviewPassed!==false||report.geometryChecksPassed!==true||report.status!=='geometry-passed-awaiting-visual-review'||report.isolationScope!=='headless-owned-sentinel'||report.cases?.length!==1)throw new Error('The side-hung cloud report does not verify this build.');
 const c=report.cases[0];
 validateSideHungReport(c,{definition:SIDE_HUNG_DEFINITION,approvedAt:'cloud-bound-request'},j.configuration,j.requestSha256);
 if(c.status!=='passed'||c.manufacturerMechanismVerified!==false||c.maximumOpeningVerified!==false||c.projectFile!=='LITHIC-Window-SideHung-Outward-HOSTED-REVIEW.rvt'||!/^[a-f0-9]{64}$/.test(c.projectSha256))throw new Error('Side-hung persistence evidence is incomplete.');
 return c;
}
