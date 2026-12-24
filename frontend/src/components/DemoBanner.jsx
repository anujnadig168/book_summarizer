import React from 'react';
import { REPOSITORY } from '../lib/demo';

const DemoBanner = () => (
  <aside className="demo-banner" aria-label="About this demo">
    <div className="container">
      <strong>Demo.</strong> These recaps were made ahead of time by the real app. To use any book and any page,{' '}
      <a href={`${REPOSITORY}#readme`}>run Dogear on your computer</a>.
    </div>
  </aside>
);

export default DemoBanner;
