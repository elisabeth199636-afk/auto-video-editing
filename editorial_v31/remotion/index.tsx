import React from 'react';
import {
  AbsoluteFill, Composition, interpolate, registerRoot, staticFile, useCurrentFrame,
} from 'remotion';

type Design = {
  version: string;
  visual: {
    colors: {paper: string; ink: string; gold: string; rule: string};
    typography: {metric: number; label: number; line_height: number};
    motion: {enter_seconds: number};
  };
  layout: {
    base_canvas: [number, number];
    margin: number;
    container_padding: number;
    line_gap: number;
    optical_balance: number;
    caption_top: number;
  };
};
type Props = {
  design?: Design;
  text?: string[];
  heading?: string;
  useLocalFont?: boolean;
};

const fps = 30;
const slant = [[0,690],[1080,483],[1080,1240],[0,1450]] as const;

function EditorialLayout({design, text = [], heading, useLocalFont}: Props) {
  const frame = useCurrentFrame();
  if (!design || design.version !== '3.1.0') {
    throw new Error('Load the V3.1 visual and layout tokens before rendering');
  }
  const {layout, visual} = design;
  const {colors, typography, motion} = visual;
  const step = typography.metric * typography.line_height + layout.line_gap;
  const width = layout.base_canvas[0];
  const left = layout.margin;
  // A conservative shared interior for the text group inside the slanted field.
  const bandStart = 690 - 207 * left / width + layout.container_padding;
  const bandEnd = 1240 - layout.container_padding;
  const height = (text.length - 1) * step + typography.metric;
  const top = bandStart + (bandEnd - bandStart - height) * layout.optical_balance;
  return (
    <AbsoluteFill style={{backgroundColor: colors.ink, color: colors.paper, fontFamily: 'AutoClip, PingFang SC, sans-serif'}}>
      {useLocalFont && <style>{`@font-face { font-family: AutoClip; src: url("${staticFile('NotoSansSC-Medium.ttf')}"); }`}</style>}
      <div style={{position:'absolute', inset:0, background:colors.gold,
        clipPath:`polygon(${slant.map(([x,y]) => `${x}px ${y}px`).join(',')})`}}/>
      <div style={{position:'absolute', top:267, left, fontSize:typography.label}}>{heading}</div>
      <div style={{position:'absolute', top:432, left, right:left, height:2, background:colors.rule}}/>
      {text.map((line,index) => {
        const progress=interpolate(frame-index*6,[0,Math.ceil(fps*motion.enter_seconds)],[0,1],
          {extrapolateLeft:'clamp',extrapolateRight:'clamp'});
        return <div key={index} style={{position:'absolute', left:left+index*48, top:top+index*step,
          fontWeight:600, fontSize:typography.metric, color:colors.ink,
          clipPath:`inset(0 ${100-progress*100}% 0 0)`}}>{line}</div>;
      })}
      <div style={{position:'absolute',top:layout.caption_top,left,fontSize:typography.label}}>版式预览 · 设计库 {design.version}</div>
    </AbsoluteFill>
  );
}

function Root() {
  return <Composition id="VisualLayoutV31" component={EditorialLayout} fps={fps}
    width={1080} height={1920} durationInFrames={60} defaultProps={{}}
    calculateMetadata={({props}) => {
      const dimensions=props.design?.layout.base_canvas;
      return dimensions ? {width: dimensions[0], height: dimensions[1]} : {};
    }}/>;
}

registerRoot(Root);
